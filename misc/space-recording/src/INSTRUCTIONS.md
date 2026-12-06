# Instructions for final distribution files

1. Obtain the original Apollo 11 audio files from the [NASA Apollo 11 Audio Archive](https://www.nasa.gov/mission_pages/apollo/apollo11_audio.html), or just use [175-AAA_snippet.mp3](./175-AAA_snippet.mp3).
   - Snippet was trimmed losslessly with FFMPEG: `ffmpeg -i 175-AAA.mp3 -t 119 -c copy 175-AAA_snippet.mp3`
2. Create a Solana wallet and get the QR code for the wallet address.
   - Pre-made one available at [solana_qr.png](./solana_qr.png). Wallet address: `83ThRwrmBavUgykzMdqfdWu2aisXRqaNzcynYKw7W3AQ`
3. Use a SSTV encoder like [QSSTV](https://github.com/ON4QZ/QSSTV) to encode the QR code into an SSTV image.
4. Use a tool like [Audacity](https://www.audacityteam.org/) to splice the SSTV audio into the Apollo 11 snippet.
5. Reduce the SSTV audio volume to be quieter than the Apollo 11 audio.
6. Using a Solana wallet, send a tiny transaction with a memo containing the flag to the address.
   - You can use [index.html](./index.html) to send the transaction with a memo via `python -m http.server`.
7. Use a Solana blockchain explorer like [Solscan](https://solscan.io/) to verify the transaction and memo.
