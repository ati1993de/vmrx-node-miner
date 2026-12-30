# VMRX Node, Miner & Wallet · 0.1.5

[Deutsche Anleitung](README.md) · [Releases](https://github.com/ati1993de/vmrx-node-miner/releases) · [Core](https://github.com/ati1993de/vmrx-core) · [Security](SECURITY.md)

**GUI only.** Windows x64 and Linux x64. No bundled daemon, wallet-RPC, automatic installer or mining activation. Separately verified VMRX Core is required. The Windows 0.1.3 integrated bundle was blocked by Windows protection; the cause remains unverified. Keep protection enabled and do not execute blocked files. The wallet is experimental, not independently audited. Do not deposit significant funds; transfers are irreversible. Public mainnet payment safety and founder-wallet recovery remain unverified.

## Start here

1. Stop previous mining, back up and close wallets, stop their service and your own node before upgrading. Keep existing data/backup folders. Never enter a seed to upgrade.
2. Download the GUI archive and SHA256SUMS from the release. Windows: `Get-FileHash VMRX-GUI-0.1.5-windows-x64.zip -Algorithm SHA256`; Linux: `sha256sum VMRX-GUI-0.1.5-linux-x64.tar.gz`. Compare the complete hash; stop on mismatch. A matching checksum is not a security audit. Extract in a new folder. Run `VMRX-Node-Miner.exe` (Windows) or `./VMRX-Node-Miner` (Linux desktop).
3. Choose English or Deutsch at the top. On **Node**, choose the separate, verified `vmrxd` executable and a dedicated data folder. Defaults RPC 29781/P2P 29780 are loopback-only. Choose a verified VMRX peer; a blank peer means isolation. Click Start node. If an external local VMRX node already runs, the GUI can monitor it but won't stop it.
4. Overview checks VMRX mainnet genesis and polls every five seconds. Wait for peers and confirmed synchronization; compare the block height independently. Mining remains unavailable at zero peers, during sync or on a wrong/unverified local RPC. Target height is shown only when the node provides it. A dash means not available.
5. Wallet (Beta) is optional. For a known, verified receiving address, go to mining directly. Otherwise choose the separate `vmrx-wallet-rpc` executable and dedicated wallet folder, start service, then New. Use a unique password ≥12 characters. Back up encrypted files in a different empty folder. Show seed only privately; write it down offline, close wallet, then restore in a new filename from height 0 and compare the entire receiving address. Stop on mismatch. No seed in any website/chat.
6. Wallet shows total and unlocked VMRX, scan height, confirmations and recent transactions. Copy the public address or transfer it to CPU mining. Sending is an explicit experimental two-step operation: enter recipient + exact VMRX amount, acknowledge recovery/risks, prepare without broadcasting, review full destination/amount/fee, then explicitly confirm irreversible relay. Cancel means no relay. Do not retry blindly after an uncertain relay.
7. Under CPU mining, paste and check the full VMRX receiving address, choose one thread initially, then Start mining and confirm. Monitor CPU heat, consumption and hashrate. Mining rewards are not guaranteed. Stop mining affects all miners on that node. Close wallet/service before stopping your app-managed node.

## Troubleshooting

- **Offline:** check executable, selected local RPC port and vmrx-node.log in the data folder.
- **No peers:** check internet and peer entry; empty deliberately isolates. A sync flag alone is insufficient.
- **Wrong chain:** select verified VMRX Core, not another Monero-derived chain. The app checks genesis before mining and wallet actions.
- **Syncing/BUSY:** wait; don't repeatedly start mining.
- **No wallet service:** use verified separate `vmrx-wallet-rpc`, local 29882 free, node synced.
- **Unavailable hashrate:** dash means no valid result, not a measured zero.

VMRX is an independent RandomX network with expected 120-second blocks, disclosed 200,000 VMRX founder share in block 1, declining base reward down to the later 0.6 VMRX tail-emission floor (not current fixed reward), and 60-block maturity for mining outputs. Actual consensus determines rewards.

## Developer checks

Python 3.12 + Tk, `python -m pip install -r requirements-build.txt`, `python -m unittest discover -s tests -v`, `python app.py --self-test` on a desktop or `xvfb-run -a python app.py --self-test`. Self-test starts no node, wallet process or mining. Builds are GUI-only.
