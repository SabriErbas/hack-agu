"""Mini karakter düzeyi GPT, yerel eğitim, doğrulama, FedAvg ve örnek metin üretimi.

Ağırlıklar safetensors ile serileştirilir: aynı ağırlık → aynı bayt → aynı sha256.
Weight tying yok (safetensors paylaşılan tensörü kaydetmez).
"""
import math
import os

import torch
import torch.nn as nn
import torch.nn.functional as F
from safetensors.torch import load as st_load
from safetensors.torch import save as st_save

CFG = dict(
    block=int(os.environ.get("MODEL_BLOCK") or 64),
    n_layer=int(os.environ.get("MODEL_LAYERS") or 3),
    n_head=int(os.environ.get("MODEL_HEADS") or 4),
    n_embd=int(os.environ.get("MODEL_EMBD") or 96),
)
if os.environ.get("TORCH_THREADS"):
    torch.set_num_threads(int(os.environ["TORCH_THREADS"]))

# Val loss artış sınırları. Gürültü atan hileci 3-5+ birim sapar; dürüst ama veriyi ezberlemeye
# başlamış worker toleransı biraz aşabilir. Tolerans ile slash sınırı arası ödülsüz bırakılır,
# ama dürüst worker'ın teminatı yanmaz.
TOLERANCE = float(os.environ.get("ACCEPT_TOLERANCE") or 0.3)
SLASH_MARGIN = float(os.environ.get("SLASH_MARGIN") or 1.0)     # bunun üstü val loss artışında slash
MIN_DELTA = 1e-6                                                # bundan küçük değişim = tembellik

ACCEPT = "accept"
UNREWARDED = "unrewarded"
SLASH = "slash"


class Vocab:
    def __init__(self, text):
        self.chars = sorted(set(text))
        self.stoi = {c: i for i, c in enumerate(self.chars)}

    def __len__(self):
        return len(self.chars)

    def encode(self, s):
        return torch.tensor([self.stoi[c] for c in s if c in self.stoi], dtype=torch.long)

    def decode(self, ids):
        return "".join(self.chars[i] for i in ids)


class Attention(nn.Module):
    def __init__(self, n_embd, n_head):
        super().__init__()
        self.n_head = n_head
        self.qkv = nn.Linear(n_embd, 3 * n_embd)
        self.proj = nn.Linear(n_embd, n_embd)

    def forward(self, x):
        b, t, c = x.shape
        q, k, v = self.qkv(x).split(c, dim=2)
        q, k, v = (z.view(b, t, self.n_head, c // self.n_head).transpose(1, 2) for z in (q, k, v))
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        return self.proj(y.transpose(1, 2).reshape(b, t, c))


class Block(nn.Module):
    def __init__(self, n_embd, n_head):
        super().__init__()
        self.ln1 = nn.LayerNorm(n_embd)
        self.attn = Attention(n_embd, n_head)
        self.ln2 = nn.LayerNorm(n_embd)
        self.mlp = nn.Sequential(nn.Linear(n_embd, 4 * n_embd), nn.GELU(), nn.Linear(4 * n_embd, n_embd))

    def forward(self, x):
        x = x + self.attn(self.ln1(x))
        return x + self.mlp(self.ln2(x))


class TinyGPT(nn.Module):
    def __init__(self, vocab_size, block, n_layer, n_head, n_embd):
        super().__init__()
        self.vocab_size, self.block = vocab_size, block
        self.tok = nn.Embedding(vocab_size, n_embd)
        self.pos = nn.Embedding(block, n_embd)
        self.blocks = nn.Sequential(*[Block(n_embd, n_head) for _ in range(n_layer)])
        self.ln = nn.LayerNorm(n_embd)
        self.head = nn.Linear(n_embd, vocab_size, bias=False)

    def forward(self, idx, targets=None):
        t = idx.shape[1]
        x = self.tok(idx) + self.pos(torch.arange(t))
        logits = self.head(self.ln(self.blocks(x)))
        if targets is None:
            return logits, None
        return logits, F.cross_entropy(logits.view(-1, logits.size(-1)), targets.reshape(-1))


def new_model(vocab_size, seed=0):
    torch.manual_seed(seed)
    return TinyGPT(vocab_size, **CFG)


def to_bytes(model) -> bytes:
    return st_save({k: v.detach().contiguous().clone() for k, v in model.state_dict().items()})


def from_bytes(data: bytes, vocab_size) -> TinyGPT:
    model = TinyGPT(vocab_size, **CFG)
    model.load_state_dict(st_load(data))
    return model


def n_params(model):
    return sum(p.numel() for p in model.parameters())


def shard(data, index, count):
    """Worker'ın veri parçası: metnin index'inci eşit dilimi."""
    n = len(data)
    return data[index * n // count:(index + 1) * n // count]


def batches(data, n, batch, seed):
    g = torch.Generator().manual_seed(seed)
    block = CFG["block"]
    for _ in range(n):
        ix = torch.randint(len(data) - block - 1, (batch,), generator=g)
        x = torch.stack([data[i:i + block] for i in ix])
        y = torch.stack([data[i + 1:i + block + 1] for i in ix])
        yield x, y


def train_local(model, data, steps=150, lr=2e-3, batch=32, seed=0, on_step=None):
    """K adım yerel eğitim (taze AdamW). Son 20 adımın ortalama loss'unu döndürür."""
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.0)
    losses = []
    for step, (x, y) in enumerate(batches(data, steps, batch, seed), 1):
        _, loss = model(x, y)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        losses.append(loss.item())
        if on_step:
            on_step(step, losses[-1])
    tail = losses[-20:]
    return sum(tail) / len(tail)


@torch.no_grad()
def evaluate(model, data, n=16, batch=32, seed=1234):
    """Sabit tohumlu batch'lerle loss: aynı model her makinede aynı sonucu verir."""
    model.eval()
    total = sum(model(x, y)[1].item() for x, y in batches(data, n, batch, seed))
    val = total / n
    return val if math.isfinite(val) else float("inf")


@torch.no_grad()
def fedavg(models):
    states = [m.state_dict() for m in models]
    avg = {k: torch.stack([s[k] for s in states]).mean(0) for k in states[0]}
    out = TinyGPT(models[0].vocab_size, **CFG)
    out.load_state_dict(avg)
    return out


@torch.no_grad()
def has_nonfinite_params(model) -> bool:
    """Model ağırlıklarında NaN veya sonsuz değer var mı?"""
    return any(not torch.isfinite(p).all() for p in model.parameters())


@torch.no_grad()
def max_delta(a, b):
    sa, sb = a.state_dict(), b.state_dict()
    deltas = [(sa[k] - sb[k]).abs().max().item() for k in sa]
    return float("nan") if any(not math.isfinite(d) for d in deltas) else max(deltas)


@torch.no_grad()
def add_noise(model, std, seed=666):
    g = torch.Generator().manual_seed(seed)
    for p in model.parameters():
        p.add_(torch.randn(p.shape, generator=g) * std)


def judge(base_val, val, delta, tol=TOLERANCE, slash_margin=SLASH_MARGIN):
    """Doğrulayıcının üç yönlü kararı: (ACCEPT | UNREWARDED | SLASH, gerekçe)."""
    if not math.isfinite(val) or not math.isfinite(delta):
        return SLASH, f"geçersiz/NaN değer (val loss {val}, delta {delta})"
    if delta < MIN_DELTA:
        return SLASH, "ağırlıklar değişmemiş (tembel)"
    if val > base_val + slash_margin:
        return SLASH, f"val loss {val:.3f} > {base_val:.3f} + {slash_margin}"
    if val <= base_val + tol:
        return ACCEPT, f"val loss {val:.3f}"
    return (
        UNREWARDED,
        f"val loss {val:.3f} (tolerans {base_val + tol:.3f} üstü, slash sınırı {base_val + slash_margin:.3f} altı)",
    )


@torch.no_grad()
def sample(model, vocab, n=140, temperature=0.8, seed=0, max_bytes=150):
    """Modelden tek satırlık örnek metin (zincire yazılır, en fazla max_bytes bayt)."""
    model.eval()
    g = torch.Generator().manual_seed(seed)
    start = vocab.encode("\n")
    idx = start.view(1, 1) if len(start) else torch.zeros((1, 1), dtype=torch.long)
    for _ in range(n):
        logits, _ = model(idx[:, -model.block:])
        probs = F.softmax(logits[:, -1, :] / temperature, dim=-1)
        idx = torch.cat([idx, torch.multinomial(probs, 1, generator=g)], dim=1)
    text = " ".join(vocab.decode(idx[0, 1:].tolist()).split())
    return text.encode("utf-8")[:max_bytes].decode("utf-8", "ignore")
