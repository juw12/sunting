# Security

Sunting is a single-user tool that runs on your own computer.

- The server binds to 127.0.0.1 only and checks the Host header, so other machines and other sites cannot call it.
- Every change needs a token that is created at start and given only to the page.
- Media paths are checked against the project folder; `..` is refused.
- The page runs under a strict Content-Security-Policy with no inline script.
- Footage, transcripts and renders stay on disk in the data folder. Nothing is uploaded.
- Network use: downloading ffmpeg, Whisper models and the optional title engines, and yt-dlp when you paste a link.

Found a problem? Open a private security advisory on the GitHub repository, or write to the owner. Please do not open a public issue for it.
