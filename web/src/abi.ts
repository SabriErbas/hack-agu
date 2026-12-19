// Kaynak: contracts/src/Pulse.sol. Kontrat değişince burayı güncelle:
//   forge inspect Pulse abi --json  (contracts/ içinde)
export const pulseAbi = [
  { type: 'function', name: 'ping', stateMutability: 'nonpayable', inputs: [{ name: 'message', type: 'string' }], outputs: [] },
  { type: 'function', name: 'totalPings', stateMutability: 'view', inputs: [], outputs: [{ type: 'uint256' }] },
  { type: 'function', name: 'pingsOf', stateMutability: 'view', inputs: [{ type: 'address' }], outputs: [{ type: 'uint256' }] },
  { type: 'function', name: 'paused', stateMutability: 'view', inputs: [], outputs: [{ type: 'bool' }] },
  {
    type: 'event',
    name: 'Pinged',
    inputs: [
      { name: 'from', type: 'address', indexed: true },
      { name: 'id', type: 'uint256', indexed: true },
      { name: 'message', type: 'string', indexed: false },
    ],
  },
] as const
