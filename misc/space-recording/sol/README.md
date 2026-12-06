# Challenge Writeup

## Intro

Listening to the audio file, we can hear phrases and English words. For example, at the very start we can hear "...one giant leap for mankind...", so we know that the audio is from the Apollo 11 moon landing (if you know your stuff). We can also hear some strange sounds in the background, and if you have not encountered it before, you probably wouldn't know that its a form of audio encoding called SSTV (Slow Scan Television). Used by NASA and amateur radio operators, it is a way to transmit images over audio.

## Your first attempt (probably)

Okay, so you figured out its SSTV one way or another. Then you try to decode it using a SSTV decoder, but you get back gibberish. The audio is too quiet and masked by the Apollo 11 audio.

## Your second attempt (maybe first)

Since you can't use the audio as-is, you need to isolate the SSTV audio from the Apollo 11 audio somehow. Using a clever trick known as phase inversion (better known as "active noise cancellation"), you can silence the Apollo 11 audio. You just need to acquire the original audio snippet somehow. Simple enough, do some Google searching (or ChatGPT'ing) and you can find the [archive of all Apollo 11 audio files](https://archive.org/details/Apollo11Audio/175-AAA.mp3). Do a little bit more searching and you can find the exact file used in the challenge, being `175-AAA.mp3`.

Throw the file into Audacity, trim it to the correct length, and use Audacity's "Invert" effect to invert the phase of the audio. Splice it into the challenge audio, and you should be able to cancel out the Apollo 11 audio (awesomesauce)! Now throw it into a SSTV decoder and you should get a QR code.

## After decoding the QR code

Now you got a QR code, only problem is that when scanning it you get some encoded text. Maybe you threw it into ChatGPT, or messed around with it enough, to figure out that its a Solana wallet address. Using a Solana blockchain explorer like [Solscan](https://solscan.io/), you can verify that the wallet address is valid.

## Final step

Since you're already on Solscan, you probably noticed that there is a _few_ transactions to the wallet address. Examining every single one of them and you will find one with a peculiar instruction to the Memo program. By examining the raw data of the transaction, you can see that it contains the flag in the memo field, thus completing the challenge :sunglasses:
