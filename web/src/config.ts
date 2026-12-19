import { createConfig, http } from 'wagmi'
import { injected } from 'wagmi/connectors'
import { monadTestnet } from 'viem/chains'
import deployments from './deployments.json' // scripts/deploy.sh yazar; commit'lenir (adresler herkese açık)

type Addr = `0x${string}`
const byChain = (deployments as Record<string, Record<string, string>>)[String(monadTestnet.id)] ?? {}
/** Kontrat adresi: önce Vercel/yerel ortam değişkeni, yoksa deployments.json. Yeni kontrat için aynı kalıbı kopyala. */
export const PULSE_ADDRESS = (import.meta.env.VITE_PULSE_ADDRESS || byChain.Pulse || '') as Addr
const RPC_URL = import.meta.env.VITE_RPC_URL ?? 'https://testnet-rpc.monad.xyz'

export const config = createConfig({
  chains: [monadTestnet],
  connectors: [injected()], // MetaMask / Rabby gibi tarayıcı cüzdanları
  transports: { [monadTestnet.id]: http(RPC_URL) },
})

export const explorerTx = (hash: string) => `https://testnet.monadvision.com/tx/${hash}`
export const explorerAddr = (a: string) => `https://testnet.monadvision.com/address/${a}`
