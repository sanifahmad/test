const http = require('http');

const url = 'http://localhost:3000/stream';
const PLAYBACK_RATE_KBPS = 128; // Standard mp3 bitrate configured in your .env
const PLAYBACK_RATE_BYTES_SEC = (PLAYBACK_RATE_KBPS * 1000) / 8; // Convert kbps to Bytes per second

let totalBytesReceived = 0;
let simulatedBufferBytes = 0;
let chunksThisSecond = 0;
let bytesThisSecond = 0;

let isPlaying = false;
const PREBUFFER_SECONDS = 2; // Highrise player waits for some data before starting
const PREBUFFER_BYTES = PLAYBACK_RATE_BYTES_SEC * PREBUFFER_SECONDS; 

console.log(`[Player] Connecting to ${url}...`);
console.log(`[Player] Expecting to consume ~${PLAYBACK_RATE_BYTES_SEC / 1024} KB per second to play smoothly.`);

http.get(url, (res) => {
    console.log(`[Player] Connected! Status: ${res.statusCode}`);
    console.log(`[Player] Headers:`, res.headers);

    res.on('data', (chunk) => {
        totalBytesReceived += chunk.length;
        simulatedBufferBytes += chunk.length;
        bytesThisSecond += chunk.length;
        chunksThisSecond++;
        
        // Simulating the player deciding to start playing
        if (!isPlaying && simulatedBufferBytes >= PREBUFFER_BYTES) {
            console.log(`[Player] 🎵 Buffer reached ${PREBUFFER_SECONDS} seconds. Starting playback!`);
            isPlaying = true;
        }
    });
    
    res.on('end', () => {
        console.log('[Player] Stream ended by server.');
        process.exit();
    });
    
    res.on('error', (err) => {
        console.error('[Player] Error:', err.message);
    });
}).on('error', (err) => {
    console.error('[Player] HTTP Request Error (Is the server running?):', err.message);
});

// The loop that "consumes" the audio as it plays (simulating speakers playing the sound)
setInterval(() => {
    if (isPlaying) {
        // Player consumes exactly 1 second of audio every 1 second
        simulatedBufferBytes -= PLAYBACK_RATE_BYTES_SEC;
        
        if (simulatedBufferBytes < 0) {
            simulatedBufferBytes = 0;
            console.log(`\n[Player] ⚠️ BUFFER UNDERRUN! The stream is too slow. The music just paused to buffer! ⚠️\n`);
            isPlaying = false; // Pause playback to prebuffer again
        }
    }
    
    const bufferSeconds = (simulatedBufferBytes / PLAYBACK_RATE_BYTES_SEC).toFixed(2);
    const speedKbps = ((bytesThisSecond * 8) / 1000).toFixed(0);
    
    console.log(`[Stats] Received: ${(bytesThisSecond/1024).toFixed(1)} KB in ${chunksThisSecond} chunks | Stream speed: ${speedKbps} kbps | Buffer health: ${bufferSeconds} seconds | Status: ${isPlaying ? '▶️ Playing' : '⏸️ Buffering'}`);
    
    chunksThisSecond = 0;
    bytesThisSecond = 0;
}, 1000);
