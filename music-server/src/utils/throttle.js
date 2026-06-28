const { Transform } = require('stream');

/**
 * A Transform stream that allows an initial "burst" of data to pass through instantly
 * (to fill client buffers), and then throttles the rest of the stream to a specific bitrate.
 */
class BurstThrottle extends Transform {
  /**
   * @param {number} bytesPerSecond - Target speed (e.g., 16384 for 128kbps)
   * @param {number} burstBytes - How many bytes to let through instantly before throttling
   */
  constructor(bytesPerSecond, burstBytes = 65536) {
    super();
    this.bytesPerSecond = bytesPerSecond;
    this.burstBytes = burstBytes;
    
    this.sentBytes = 0;
    this.startTime = Date.now();
  }

  _transform(chunk, encoding, callback) {
    this.sentBytes += chunk.length;
    
    // If we are still within the burst limit, send immediately
    if (this.sentBytes <= this.burstBytes) {
      // Reset the start time so the throttling starts measuring from the end of the burst
      this.startTime = Date.now();
      this.push(chunk);
      return callback();
    }

    // Calculate how much data we've sent AFTER the burst
    const throttledBytes = this.sentBytes - this.burstBytes;
    
    // How much time SHOULD have passed to send this much data at the target bitrate?
    const expectedTimeMs = (throttledBytes / this.bytesPerSecond) * 1000;
    const elapsedTimeMs = Date.now() - this.startTime;

    const delay = expectedTimeMs - elapsedTimeMs;

    if (delay > 0) {
      setTimeout(() => {
        this.push(chunk);
        callback();
      }, delay);
    } else {
      this.push(chunk);
      callback();
    }
  }
}

module.exports = { BurstThrottle };
