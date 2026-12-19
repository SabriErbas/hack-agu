import { createConfig, http } from 'wagmi'
import { injected } from 'wagmi/connectors'
import { monadTestnet } from 'viem/chains'

export const PULSE_ADDRESS = (import.meta.env.VITE_PULSE_ADDRESS ?? '') as `0x${string}`
const RPC_URL = import.meta.env.VITE_RPC_URL ?? 'https://testnet-rpc.monad.xyz'

export const config = createConfig({
  chains: [monadTestnet],
  connectors: [injected()], // MetaMask / Rabby gibi tarayıcı cüzdanları
  transports: { [monadTestnet.id]: http(RPC_URL) },
})

export const explorerTx = (hash: string) => `https://testnet.monadvision.com/tx/${hash}`
export const explorerAddr = (a: string) => `https://testnet.monadvision.com/address/${a}`
