import { useState } from 'react'
import {
  useConnect, useConnection, useDisconnect, useReadContract, useSwitchChain,
  useWaitForTransactionReceipt, useWatchContractEvent, useWriteContract,
} from 'wagmi'
import { monadTestnet } from 'viem/chains'
import { PULSE_ADDRESS, explorerAddr, explorerTx } from './config'
import { pulseAbi } from './abi/Pulse'

type Entry = { id: string; from: string; message: string }

export default function App() {
  const { address, chainId, isConnected } = useConnection()
  const { connect, connectors, isPending: connecting } = useConnect()
  const { disconnect } = useDisconnect()
  const { switchChain } = useSwitchChain()
  const [message, setMessage] = useState('')
  const [feed, setFeed] = useState<Entry[]>([])

  const total = useReadContract({ abi: pulseAbi, address: PULSE_ADDRESS, functionName: 'totalPings' })
  const { writeContract, data: hash, isPending, error, reset } = useWriteContract()
  const receipt = useWaitForTransactionReceipt({ hash })

  // Canlı olay akışı: yeni ping gelince listeye ekle
  useWatchContractEvent({
    abi: pulseAbi, address: PULSE_ADDRESS, eventName: 'Pinged',
    onLogs(logs) {
      setFeed((f) => [
        ...logs.map((l) => ({ id: String(l.args.id), from: String(l.args.from), message: String(l.args.message) })),
        ...f,
      ].slice(0, 20))
      total.refetch()
    },
  })

  const wrongChain = isConnected && chainId !== monadTestnet.id
  const noContract = !PULSE_ADDRESS

  return (
    <main className="mx-auto max-w-xl p-6 font-sans">
      <h1 className="text-3xl font-bold">Monad Pulse</h1>
      <p className="text-sm text-gray-500">Genel iskelet: fikir seçilince uyarlanacak.</p>

      <section className="mt-6 rounded-xl border p-4">
        {!isConnected ? (
          <button className="rounded bg-violet-600 px-4 py-2 text-white disabled:opacity-50"
            disabled={connecting || connectors.length === 0}
            onClick={() => connect({ connector: connectors[0] })}>
            {connecting ? 'Bağlanıyor…' : 'Cüzdan bağla'}
          </button>
        ) : (
          <div className="flex items-center justify-between gap-2 text-sm">
            <span className="truncate font-mono">{address}</span>
            <button className="underline" onClick={() => disconnect()}>Çıkış</button>
          </div>
        )}
        {wrongChain && (
          <button className="mt-3 rounded bg-amber-500 px-3 py-1 text-white"
            onClick={() => switchChain({ chainId: monadTestnet.id })}>
            Monad testnet'e geç
          </button>
        )}
      </section>

      {noContract && (
        <p className="mt-4 rounded bg-amber-100 p-3 text-sm">
          Kontrat adresi yok: <code>make deploy</code> çalıştır (ya da <code>VITE_PULSE_ADDRESS</code> ver).
        </p>
      )}

      <section className="mt-4 rounded-xl border p-4">
        <p className="text-sm">Toplam ping: <b>{total.data?.toString() ?? '–'}</b>
          {!noContract && <> · <a className="underline" href={explorerAddr(PULSE_ADDRESS)} target="_blank">kontrat</a></>}
        </p>
        <form className="mt-3 flex gap-2" onSubmit={(e) => {
          e.preventDefault(); reset()
          writeContract({ abi: pulseAbi, address: PULSE_ADDRESS, functionName: 'ping', args: [message] })
          setMessage('')
        }}>
          <input className="flex-1 rounded border px-3 py-2" maxLength={140} placeholder="Mesaj (140 karakter)"
            value={message} onChange={(e) => setMessage(e.target.value)} />
          <button className="rounded bg-violet-600 px-4 py-2 text-white disabled:opacity-50"
            disabled={!isConnected || wrongChain || noContract || isPending || receipt.isLoading}>
            {isPending ? 'Cüzdanda onayla…' : receipt.isLoading ? 'Bekleniyor…' : 'Ping at'}
          </button>
        </form>
        {hash && <p className="mt-2 text-sm">
          <a className="underline" href={explorerTx(hash)} target="_blank">İşlem: {hash.slice(0, 12)}…</a>
          {receipt.isSuccess && ' ✓ onaylandı'}
        </p>}
        {error && <p className="mt-2 text-sm text-red-600">{error.message.split('\n')[0]}</p>}
      </section>

      <section className="mt-4">
        <h2 className="font-semibold">Canlı akış</h2>
        <ul className="mt-2 space-y-1 text-sm">
          {feed.length === 0 && <li className="text-gray-400">Henüz ping yok.</li>}
          {feed.map((e) => (
            <li key={e.id} className="rounded border px-3 py-1">
              <span className="font-mono text-xs text-gray-500">#{e.id} {e.from.slice(0, 8)}…</span> {e.message}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
