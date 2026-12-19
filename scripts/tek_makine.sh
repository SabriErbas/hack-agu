#!/usr/bin/env bash
# Tek makinede (A) tam İmece demosu / B planı:
#   1. node/blobstore.py              (blob deposu + dashboard)
#   2. node/validator.py              (iş veren / doğrulayıcı, PRIVATE_KEY)
#   3. node/worker.py --key-env W1_KEY            (dürüst worker 1)
#   4. node/worker.py --key-env W2_KEY            (dürüst worker 2)
#   5. node/worker.py --key-env CH_KEY --cheat    (hileci worker)
#
# Anahtarlar yalnızca .env / ortam değişkeni adıyla okunur; dosyada anahtar
# tutulmaz ve ekrana yazdırılmaz. Ctrl-C tüm alt süreçleri temiz kapatır.

set -euo pipefail

ORIG_PWD="$PWD"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env"

JOB_ARG=""
STEPS_ARG=""
MIN_WORKERS=3
USE_FILE_BLOBS=0
PROGRESS_EVERY_ARG=""

usage() {
  cat <<'EOF'
Kullanım: scripts/tek_makine.sh [seçenekler]

Tek makinede (A) 5 İmece sürecini birlikte başlatır:
  blobstore, validator (PRIVATE_KEY), w1 (W1_KEY), w2 (W2_KEY), cheater (CH_KEY --cheat).
Her süreç çıktısını ayrı log dosyasına yazar; Ctrl-C tüm süreçleri temiz kapatır.

Seçenekler:
  --job <N>              İş numarası (varsayılan: .env JOB_ID veya shared/deployment.json)
  --steps <N>            Worker tur başına yerel eğitim adımı (LOCAL_STEPS değerini ezer)
  --min-workers <N>      Doğrulayıcının işi başlatmak için bekleyeceği worker sayısı (varsayılan: 3)
  --file-blobs           Worker ve doğrulayıcı için BLOB_URL=file://./blobs kullan (B planı;
                         dashboard için blobstore yine de çalışır)
  --progress-every <N>   Dürüst worker'lar her N adımda zincire canlı ilerleme yazar
  -h, --help             Bu yardımı göster ve çık

Ortam değişkenleri:
  BLOB_PORT                 Blob deposu ve dashboard portu (varsayılan: 8000)
  LOG_DIR                   Log klasörü (varsayılan: <repo>/blobs/logs)
  TEK_MAKINE_BLOB_URL       Worker/doğrulayıcı için özel BLOB_URL (varsayılan: http://127.0.0.1:<port>;
                            .env'de BLOB_URL=file://... varsa o korunur)
  TEK_MAKINE_TORCH_THREADS  PyTorch iş parçacığı sayısı (varsayılan: CPU <= 4 ise 1, değilse 2)

Gerekli .env değişkenleri (değerleri asla yazdırılmaz):
  PRIVATE_KEY, W1_KEY, W2_KEY, CH_KEY

Örnekler:
  scripts/tek_makine.sh
  scripts/tek_makine.sh --job 3 --steps 100 --progress-every 50
  scripts/tek_makine.sh --file-blobs --job 3
EOF
}

is_pos_int() {
  [[ "$1" =~ ^[1-9][0-9]*$ ]]
}

is_nonneg_int() {
  [[ "$1" =~ ^[0-9]+$ ]]
}

require_arg_value() {
  local opt="$1"
  local has_next="$2"
  if [[ "$has_next" != "1" ]]; then
    echo "Hata: $opt için bir değer gerekli." >&2
    echo "Yardım için: $0 --help" >&2
    exit 2
  fi
}

while (( $# > 0 )); do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --job)
      require_arg_value "$1" $(( $# >= 2 ? 1 : 0 ))
      JOB_ARG="$2"
      shift 2
      ;;
    --job=*)
      JOB_ARG="${1#*=}"
      shift
      ;;
    --steps)
      require_arg_value "$1" $(( $# >= 2 ? 1 : 0 ))
      STEPS_ARG="$2"
      shift 2
      ;;
    --steps=*)
      STEPS_ARG="${1#*=}"
      shift
      ;;
    --min-workers)
      require_arg_value "$1" $(( $# >= 2 ? 1 : 0 ))
      MIN_WORKERS="$2"
      shift 2
      ;;
    --min-workers=*)
      MIN_WORKERS="${1#*=}"
      shift
      ;;
    --progress-every)
      require_arg_value "$1" $(( $# >= 2 ? 1 : 0 ))
      PROGRESS_EVERY_ARG="$2"
      shift 2
      ;;
    --progress-every=*)
      PROGRESS_EVERY_ARG="${1#*=}"
      shift
      ;;
    --file-blobs)
      USE_FILE_BLOBS=1
      shift
      ;;
    *)
      echo "Hata: bilinmeyen seçenek: $1" >&2
      echo "Yardım için: $0 --help" >&2
      exit 2
      ;;
  esac
done

if [[ -n "$JOB_ARG" ]] && ! is_pos_int "$JOB_ARG"; then
  echo "Hata: --job pozitif bir tam sayı olmalı (verilen: $JOB_ARG)." >&2
  exit 2
fi
if [[ -n "$STEPS_ARG" ]] && ! is_pos_int "$STEPS_ARG"; then
  echo "Hata: --steps pozitif bir tam sayı olmalı (verilen: $STEPS_ARG)." >&2
  exit 2
fi
if ! is_pos_int "$MIN_WORKERS"; then
  echo "Hata: --min-workers pozitif bir tam sayı olmalı (verilen: $MIN_WORKERS)." >&2
  exit 2
fi
if [[ -n "$PROGRESS_EVERY_ARG" ]] && ! is_nonneg_int "$PROGRESS_EVERY_ARG"; then
  echo "Hata: --progress-every 0 veya pozitif bir tam sayı olmalı (verilen: $PROGRESS_EVERY_ARG)." >&2
  exit 2
fi

# ------------------------------------------------------------------ yardımcılar

trim_ws() {
  local s="$1"
  s="${s#"${s%%[![:space:]]*}"}"
  s="${s%"${s##*[![:space:]]}"}"
  printf '%s' "$s"
}

# .env dosyasından tek bir anahtarın değerini node/common.py kurallarıyla okur.
# İlk eşleşmede durur (common.py os.environ.setdefault ile aynı davranış).
env_file_get() {
  local target="$1"
  local line key val
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    line="$(trim_ws "$line")"
    [[ -z "$line" || "$line" == \#* || "$line" != *=* ]] && continue
    key="$(trim_ws "${line%%=*}")"
    [[ "$key" == "$target" ]] || continue
    val="${line#*=}"
    if [[ "$val" == *" #"* ]]; then
      val="${val%% \#*}"
    fi
    val="$(trim_ws "$val")"
    while [[ "$val" == \"* ]]; do val="${val#\"}"; done
    while [[ "$val" == *\" ]]; do val="${val%\"}"; done
    while [[ "$val" == \'* ]]; do val="${val#\'}"; done
    while [[ "$val" == *\' ]]; do val="${val%\'}"; done
    printf '%s' "$val"
    return 0
  done < "$ENV_FILE"
  return 1
}

get_effective_env() {
  local var="$1"
  if [[ -n "${!var+x}" ]]; then
    printf '%s' "${!var}"
    return 0
  fi
  env_file_get "$var"
}

has_env_value() {
  local var="$1"
  local val=""
  if [[ -n "${!var+x}" ]]; then
    val="$(trim_ws "${!var}")"
  else
    val="$(env_file_get "$var" || true)"
    val="$(trim_ws "$val")"
  fi
  [[ -n "$val" ]]
}

# ------------------------------------------------------------------ ön kontroller

if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PYTHON="$ROOT/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="$(command -v python3)"
else
  echo "Hata: Python bulunamadı ($ROOT/.venv/bin/python veya python3 gerekli)." >&2
  exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Hata: .env dosyası bulunamadı ($ENV_FILE)." >&2
  echo "Önce 'cp -n .env.example .env' çalıştırıp PRIVATE_KEY, W1_KEY, W2_KEY ve CH_KEY anahtarlarını ekleyin." >&2
  exit 1
fi

MISSING_KEYS=()
for key_name in PRIVATE_KEY W1_KEY W2_KEY CH_KEY; do
  if ! has_env_value "$key_name"; then
    MISSING_KEYS+=("$key_name")
  fi
done

if (( ${#MISSING_KEYS[@]} > 0 )); then
  missing_csv="$(printf '%s, ' "${MISSING_KEYS[@]}")"
  missing_csv="${missing_csv%, }"
  echo "Hata: .env dosyasında eksik veya boş anahtar(lar): $missing_csv" >&2
  echo "Lütfen $ENV_FILE içine bu değişkenleri ekleyin (ör. 'python node/cli.py new-wallet')." >&2
  echo "Not: Güvenlik nedeniyle özel anahtar değerleri terminale yazdırılmaz." >&2
  exit 1
fi

if [[ ! -f "$ROOT/data/val.txt" ]]; then
  echo "Hata: doğrulama verisi bulunamadı ($ROOT/data/val.txt)." >&2
  echo "Önce '$PYTHON node/prepare_data.py shakespeare' çalıştırın (val.txt yalnızca A makinesinde üretilir)." >&2
  exit 1
fi

BLOB_PORT="$(get_effective_env "BLOB_PORT" || true)"
BLOB_PORT="$(trim_ws "$BLOB_PORT")"
BLOB_PORT="${BLOB_PORT:-8000}"
if ! is_pos_int "$BLOB_PORT"; then
  echo "Hata: BLOB_PORT geçerli bir port numarası değil (değer: $BLOB_PORT)." >&2
  exit 1
fi

ENV_BLOB_URL="$(get_effective_env "BLOB_URL" || true)"
ENV_BLOB_URL="$(trim_ws "$ENV_BLOB_URL")"
if (( USE_FILE_BLOBS == 1 )); then
  EFFECTIVE_BLOB_URL="file://./blobs"
elif [[ -n "${TEK_MAKINE_BLOB_URL:-}" ]]; then
  EFFECTIVE_BLOB_URL="$TEK_MAKINE_BLOB_URL"
elif [[ "$ENV_BLOB_URL" == file://* ]]; then
  EFFECTIVE_BLOB_URL="$ENV_BLOB_URL"
else
  EFFECTIVE_BLOB_URL="http://127.0.0.1:${BLOB_PORT}"
fi

CPU_COUNT="$(nproc 2>/dev/null || echo 4)"
if [[ -n "${TEK_MAKINE_TORCH_THREADS:-}" ]]; then
  if ! is_pos_int "$TEK_MAKINE_TORCH_THREADS"; then
    echo "Hata: TEK_MAKINE_TORCH_THREADS pozitif bir tam sayı olmalı." >&2
    exit 1
  fi
  TORCH_THREADS_EFFECTIVE="$TEK_MAKINE_TORCH_THREADS"
elif [[ "$CPU_COUNT" -le 4 ]]; then
  TORCH_THREADS_EFFECTIVE=1
else
  TORCH_THREADS_EFFECTIVE=2
fi

if [[ -n "${LOG_DIR:-}" ]]; then
  if [[ "$LOG_DIR" != /* ]]; then
    LOG_DIR="$ORIG_PWD/$LOG_DIR"
  fi
else
  LOG_DIR="$ROOT/blobs/logs"
fi
mkdir -p "$LOG_DIR"

cd "$ROOT"

# ------------------------------------------------------------------ HTTP / port yardımcıları

http_get() {
  local url="$1"
  if command -v curl >/dev/null 2>&1; then
    curl -fsS --max-time 2 "$url" 2>/dev/null
  else
    "$PYTHON" -c '
import sys, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1], timeout=2) as r:
        if r.status == 200:
            sys.stdout.write(r.read().decode("utf-8", "ignore"))
        else:
            sys.exit(1)
except Exception:
    sys.exit(1)
' "$url" 2>/dev/null
  fi
}

port_is_open() {
  local port="$1"
  "$PYTHON" -c '
import socket, sys
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(0.5)
try:
    s.connect(("127.0.0.1", int(sys.argv[1])))
    sys.exit(0)
except OSError:
    sys.exit(1)
finally:
    s.close()
' "$port" 2>/dev/null
}

last_log_line() {
  local f="$1"
  [[ -f "$f" ]] || return 0
  awk 'NF { line = $0 } END { print line }' "$f" 2>/dev/null || true
}

print_log_tail() {
  local f="$1"
  local n="${2:-25}"
  if [[ -f "$f" ]]; then
    echo "--- Son log satırları ($f) ---" >&2
    tail -n "$n" "$f" >&2 || true
    echo "--------------------------------" >&2
  fi
}

# ------------------------------------------------------------------ süreç yönetimi ve temizlik

PROC_PIDS=()
PID_BLOBSTORE=""
PID_VALIDATOR=""
PID_W1=""
PID_W2=""
PID_CHEATER=""
CLEANED_UP=0
INTERRUPTED=0
SIGNAL_CODE=0

stop_pids() {
  local alive=()
  local pid
  for pid in "$@"; do
    [[ -n "$pid" ]] || continue
    if kill -0 "$pid" 2>/dev/null; then
      alive+=("$pid")
    fi
  done
  (( ${#alive[@]} == 0 )) && return 0

  for pid in "${alive[@]}"; do
    kill -TERM "$pid" 2>/dev/null || true
  done

  local i still_alive
  for (( i = 0; i < 30; i++ )); do
    still_alive=0
    for pid in "${alive[@]}"; do
      if kill -0 "$pid" 2>/dev/null; then
        still_alive=1
        break
      fi
    done
    (( still_alive == 0 )) && break
    sleep 0.1
  done

  for pid in "${alive[@]}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill -KILL "$pid" 2>/dev/null || true
    fi
  done

  for pid in "${alive[@]}"; do
    wait "$pid" 2>/dev/null || true
  done
}

cleanup() {
  (( CLEANED_UP == 1 )) && return 0
  CLEANED_UP=1
  trap - INT TERM EXIT
  if (( ${#PROC_PIDS[@]} > 0 )); then
    if (( INTERRUPTED == 1 )); then
      echo ""
      echo "[tek_makine] Durdurma sinyali alındı; tüm alt süreçler kapatılıyor..."
    fi
    stop_pids "${PROC_PIDS[@]}"
  fi
}

on_int() {
  INTERRUPTED=1
  SIGNAL_CODE=130
  cleanup
  exit "$SIGNAL_CODE"
}

on_term() {
  INTERRUPTED=1
  SIGNAL_CODE=143
  cleanup
  exit "$SIGNAL_CODE"
}

trap 'on_int' INT
trap 'on_term' TERM
trap 'cleanup' EXIT

# ------------------------------------------------------------------ 1. blobstore.py

BLOBSTORE_URL="http://127.0.0.1:${BLOB_PORT}"
REUSED_BLOBSTORE=0

if port_is_open "$BLOB_PORT"; then
  cfg_json="$(http_get "${BLOBSTORE_URL}/config" || true)"
  if [[ "$cfg_json" == *'"chainId"'* && "$cfg_json" == *'"explorer"'* ]] && http_get "${BLOBSTORE_URL}/abi" >/dev/null; then
    REUSED_BLOBSTORE=1
    echo "[tek_makine] Port $BLOB_PORT üzerinde İmece blobstore zaten çalışıyor; mevcut sunucu kullanılacak."
    printf '[tek_makine] Mevcut blobstore kullanılıyor: %s\n' "$BLOBSTORE_URL" > "$LOG_DIR/blobstore.log"
  else
    echo "Hata: 127.0.0.1:${BLOB_PORT} portu başka bir süreç tarafından kullanılıyor." >&2
    echo "O süreci kapatın veya farklı port deneyin: BLOB_PORT=8001 $0" >&2
    exit 1
  fi
else
  blob_env=(PYTHONUNBUFFERED=1 BLOB_PORT="$BLOB_PORT")
  if [[ -n "$JOB_ARG" ]]; then
    blob_env+=(JOB_ID="$JOB_ARG")
  fi
  env "${blob_env[@]}" "$PYTHON" -u "$ROOT/node/blobstore.py" > "$LOG_DIR/blobstore.log" 2>&1 &
  PID_BLOBSTORE=$!
  PROC_PIDS+=("$PID_BLOBSTORE")

  ready=0
  for (( i = 0; i < 60; i++ )); do
    if ! kill -0 "$PID_BLOBSTORE" 2>/dev/null; then
      rc=0
      wait "$PID_BLOBSTORE" 2>/dev/null || rc=$?
      echo "Hata: blobstore.py beklenmedik biçimde kapandı (kod $rc)." >&2
      print_log_tail "$LOG_DIR/blobstore.log"
      exit 1
    fi
    if http_get "${BLOBSTORE_URL}/config" >/dev/null; then
      ready=1
      break
    fi
    sleep 0.25
  done

  if (( ready == 0 )); then
    echo "Hata: blobstore.py 15 sn içinde ${BLOBSTORE_URL}/config üzerinde yanıt vermedi." >&2
    print_log_tail "$LOG_DIR/blobstore.log"
    exit 1
  fi
fi

# ------------------------------------------------------------------ 2-5. validator ve worker'lar

COMMON_NODE_ENV=(
  PYTHONUNBUFFERED=1
  BLOB_URL="$EFFECTIVE_BLOB_URL"
  TORCH_THREADS="$TORCH_THREADS_EFFECTIVE"
  OMP_NUM_THREADS="$TORCH_THREADS_EFFECTIVE"
  MKL_NUM_THREADS="$TORCH_THREADS_EFFECTIVE"
)

VALIDATOR_ARGS=(--key-env PRIVATE_KEY --min-workers "$MIN_WORKERS")
W1_ARGS=(--key-env W1_KEY)
W2_ARGS=(--key-env W2_KEY)
CH_ARGS=(--key-env CH_KEY --cheat)

if [[ -n "$JOB_ARG" ]]; then
  VALIDATOR_ARGS+=(--job "$JOB_ARG")
  W1_ARGS+=(--job "$JOB_ARG")
  W2_ARGS+=(--job "$JOB_ARG")
  CH_ARGS+=(--job "$JOB_ARG")
fi

if [[ -n "$STEPS_ARG" ]]; then
  W1_ARGS+=(--steps "$STEPS_ARG")
  W2_ARGS+=(--steps "$STEPS_ARG")
  CH_ARGS+=(--steps "$STEPS_ARG")
fi

if [[ -n "$PROGRESS_EVERY_ARG" ]]; then
  W1_ARGS+=(--progress-every "$PROGRESS_EVERY_ARG")
  W2_ARGS+=(--progress-every "$PROGRESS_EVERY_ARG")
fi

env "${COMMON_NODE_ENV[@]}" "$PYTHON" -u "$ROOT/node/validator.py" "${VALIDATOR_ARGS[@]}" > "$LOG_DIR/validator.log" 2>&1 &
PID_VALIDATOR=$!
PROC_PIDS+=("$PID_VALIDATOR")

sleep 0.2
env "${COMMON_NODE_ENV[@]}" "$PYTHON" -u "$ROOT/node/worker.py" "${W1_ARGS[@]}" > "$LOG_DIR/w1.log" 2>&1 &
PID_W1=$!
PROC_PIDS+=("$PID_W1")

sleep 0.2
env "${COMMON_NODE_ENV[@]}" "$PYTHON" -u "$ROOT/node/worker.py" "${W2_ARGS[@]}" > "$LOG_DIR/w2.log" 2>&1 &
PID_W2=$!
PROC_PIDS+=("$PID_W2")

sleep 0.2
env "${COMMON_NODE_ENV[@]}" "$PYTHON" -u "$ROOT/node/worker.py" "${CH_ARGS[@]}" > "$LOG_DIR/cheater.log" 2>&1 &
PID_CHEATER=$!
PROC_PIDS+=("$PID_CHEATER")

# ------------------------------------------------------------------ başlangıç özeti

echo "============================================================"
echo "İmece tek makine koşusu başladı"
echo "  Dashboard   : http://localhost:${BLOB_PORT}"
echo "  Blob URL    : ${EFFECTIVE_BLOB_URL}"
echo "  Python      : ${PYTHON}"
echo "  Torch thread: ${TORCH_THREADS_EFFECTIVE} (CPU: ${CPU_COUNT})"
echo "  Log klasörü : ${LOG_DIR}"
echo "  Süreçler:"
if (( REUSED_BLOBSTORE == 1 )); then
  printf '    blobstore   : mevcut (port %s) → %s/blobstore.log\n' "$BLOB_PORT" "$LOG_DIR"
else
  printf '    blobstore   : PID %-8s → %s/blobstore.log\n' "$PID_BLOBSTORE" "$LOG_DIR"
fi
printf '    validator   : PID %-8s → %s/validator.log\n' "$PID_VALIDATOR" "$LOG_DIR"
printf '    w1 (dürüst) : PID %-8s → %s/w1.log\n' "$PID_W1" "$LOG_DIR"
printf '    w2 (dürüst) : PID %-8s → %s/w2.log\n' "$PID_W2" "$LOG_DIR"
printf '    cheater     : PID %-8s → %s/cheater.log\n' "$PID_CHEATER" "$LOG_DIR"
echo "------------------------------------------------------------"
echo "Tüm logları canlı izlemek için: tail -f \"${LOG_DIR}\"/*.log"
echo "Durdurmak için Ctrl-C basın."
echo "============================================================"

# ------------------------------------------------------------------ izleme döngüsü

VALIDATOR_LINES_SHOWN=0
stream_validator_log() {
  [[ -f "$LOG_DIR/validator.log" ]] || return 0
  local total
  total="$(wc -l < "$LOG_DIR/validator.log" 2>/dev/null || echo 0)"
  total="${total//[[:space:]]/}"
  if (( total > VALIDATOR_LINES_SHOWN )); then
    tail -n +"$((VALIDATOR_LINES_SHOWN + 1))" "$LOG_DIR/validator.log" | head -n "$((total - VALIDATOR_LINES_SHOWN))" || true
    VALIDATOR_LINES_SHOWN="$total"
  fi
}

VALIDATOR_DONE=0
W1_DONE=0
W2_DONE=0
CH_DONE=0
FAILED=0
FAIL_NAME=""
FAIL_RC=0

while (( VALIDATOR_DONE == 0 && FAILED == 0 )); do
  stream_validator_log

  if [[ -n "$PID_BLOBSTORE" ]] && ! kill -0 "$PID_BLOBSTORE" 2>/dev/null; then
    rc=0
    wait "$PID_BLOBSTORE" 2>/dev/null || rc=$?
    FAILED=1
    FAIL_NAME="blobstore"
    FAIL_RC="$rc"
    break
  fi

  if ! kill -0 "$PID_VALIDATOR" 2>/dev/null; then
    rc=0
    wait "$PID_VALIDATOR" 2>/dev/null || rc=$?
    stream_validator_log
    if (( rc == 0 )); then
      VALIDATOR_DONE=1
    else
      FAILED=1
      FAIL_NAME="validator"
      FAIL_RC="$rc"
    fi
    break
  fi

  if (( W1_DONE == 0 )) && ! kill -0 "$PID_W1" 2>/dev/null; then
    rc=0
    wait "$PID_W1" 2>/dev/null || rc=$?
    W1_DONE=1
    if (( rc != 0 )); then
      FAILED=1
      FAIL_NAME="w1"
      FAIL_RC="$rc"
      break
    fi
    echo "[tek_makine] w1 kapandı (kod 0): $(last_log_line "$LOG_DIR/w1.log")"
  fi

  if (( W2_DONE == 0 )) && ! kill -0 "$PID_W2" 2>/dev/null; then
    rc=0
    wait "$PID_W2" 2>/dev/null || rc=$?
    W2_DONE=1
    if (( rc != 0 )); then
      FAILED=1
      FAIL_NAME="w2"
      FAIL_RC="$rc"
      break
    fi
    echo "[tek_makine] w2 kapandı (kod 0): $(last_log_line "$LOG_DIR/w2.log")"
  fi

  if (( CH_DONE == 0 )) && ! kill -0 "$PID_CHEATER" 2>/dev/null; then
    rc=0
    wait "$PID_CHEATER" 2>/dev/null || rc=$?
    CH_DONE=1
    if (( rc != 0 )); then
      FAILED=1
      FAIL_NAME="cheater"
      FAIL_RC="$rc"
      break
    fi
    echo "[tek_makine] cheater kapandı (kod 0): $(last_log_line "$LOG_DIR/cheater.log")"
  fi

  sleep 0.5
done

if (( FAILED == 1 )); then
  echo "" >&2
  echo "[tek_makine] Hata: '${FAIL_NAME}' süreci beklenmedik biçimde durdu (çıkış kodu: ${FAIL_RC}). Tüm süreçler kapatılıyor." >&2
  print_log_tail "$LOG_DIR/${FAIL_NAME}.log" 25
  exit $(( FAIL_RC != 0 ? FAIL_RC : 1 ))
fi

# Doğrulayıcı temiz kapandı: dürüst worker'ların withdraw işlemini tamamlaması için kısa süre bekle
if (( W1_DONE == 0 || W2_DONE == 0 || CH_DONE == 0 )); then
  echo "[tek_makine] Doğrulayıcı tamamlandı; kalan worker'ların ödül çekimi bekleniyor (en fazla 15 sn)..."
  for (( i = 0; i < 30; i++ )); do
    if (( W1_DONE == 0 )) && ! kill -0 "$PID_W1" 2>/dev/null; then
      rc=0
      wait "$PID_W1" 2>/dev/null || rc=$?
      W1_DONE=1
      echo "[tek_makine] w1 kapandı (kod ${rc}): $(last_log_line "$LOG_DIR/w1.log")"
    fi
    if (( W2_DONE == 0 )) && ! kill -0 "$PID_W2" 2>/dev/null; then
      rc=0
      wait "$PID_W2" 2>/dev/null || rc=$?
      W2_DONE=1
      echo "[tek_makine] w2 kapandı (kod ${rc}): $(last_log_line "$LOG_DIR/w2.log")"
    fi
    if (( CH_DONE == 0 )) && ! kill -0 "$PID_CHEATER" 2>/dev/null; then
      rc=0
      wait "$PID_CHEATER" 2>/dev/null || rc=$?
      CH_DONE=1
      echo "[tek_makine] cheater kapandı (kod ${rc}): $(last_log_line "$LOG_DIR/cheater.log")"
    fi
    if (( W1_DONE == 1 && W2_DONE == 1 && CH_DONE == 1 )); then
      break
    fi
    sleep 0.5
  done
fi

echo "============================================================"
echo "İmece tek makine koşusu tamamlandı"
echo "  validator : $(last_log_line "$LOG_DIR/validator.log")"
echo "  w1        : $(last_log_line "$LOG_DIR/w1.log")"
echo "  w2        : $(last_log_line "$LOG_DIR/w2.log")"
echo "  cheater   : $(last_log_line "$LOG_DIR/cheater.log")"
echo "  Loglar    : ${LOG_DIR}"
if (( REUSED_BLOBSTORE == 1 )); then
  echo "  Not       : Önceden çalışan blobstore açık bırakıldı (http://localhost:${BLOB_PORT})."
else
  echo "  Not       : blobstore kapatılıyor."
fi
echo "============================================================"
exit 0
