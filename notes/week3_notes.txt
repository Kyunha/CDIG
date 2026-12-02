CDIG Week 3

1. FREQUENCY OFFSET: ORIGIN AND EFFECT
   - Sender and receiver local oscillators are not perfectly matched, so the received carrier is shifted by a Carrier Frequency Offset (CFO).
   - A CFO of df radians per sample rotates each received sample: s[n] is multiplied by exp(j n df).
   - If uncorrected, the constellation rotates progressively within the frame, subcarriers lose phase coherence, pilot-based tracking fails, and higher-order modulation cannot be decoded.
   - The short preamble is used because it repeats every 16 samples; a lag-16 autocorrelation isolates the CFO phase.

2. ESTIMATION ALGORITHM (SECTION 2.3, EQS. 4-5)
   - Compute the lag-16 autocorrelation over the short training sequence:
     A = sum_{n=0}^{Nshort-1-16} s[n] * conj(s[n+16]).
   - Ideally s[n] is similar to s[n+16], so each product is real and positive.
   - With CFO, the argument of each product is approximately 16 * df; therefore:
     df = (1/16) * arg(A).
   - Using arg(sum) instead of averaging individual arg() values weights strong samples more and is more robust to noise.
   - Nshort = 160 samples (10 repetitions of 16), so 144 lag-16 products are summed.
   - Correction: s[n] <- s[n] * exp(j n df), which de-rotates the whole frame (Eq. 5).
   - Estimation range: arg in (-pi, pi] implies df in (-pi/16, pi/16] rad/sample.
     - 20 Msps (802.11a/g): |CFO| < 625 kHz.
     - 10 Msps (802.11p): |CFO| < 312.5 kHz.
   - Typical 20 ppm oscillator error at 5 GHz is about 100 kHz, so the range is sufficient; larger offsets alias and are estimated incorrectly.

3. WHERE IT IS IMPLEMENTED
   - Paper: OFDM Sync Long (Section 2.3) estimates and corrects the CFO using only the short training sequence.
   - Current gr-ieee802-11 code: coarse CFO is estimated and removed in OFDM Sync Short (arg of the lag-16 autocorrelation divided by 16, attached to the "wifi_start" tag); OFDM Sync Long then estimates a residual CFO from the two long-training peaks, which are 64 samples apart, and applies the final correction.
   - Both blocks attach the frequency estimate to the stream tag so later blocks (for example, sampling offset correction) can reuse it.
   - The paper's Eq. 4 describes the coarse estimate; the residual LTF estimate uses arg(peak1 * conj(peak2)) / 64.

4. TUNABLE PARAMETERS
   - Fixed by the standard: lag = 16, Nshort = 160, FFT size = 64, CP = 16 samples.
   - In OFDM Sync Long: sync_length (matched-filter search window; 320 samples in the reference flowgraph, 240 is the block default), plus log/debug options.
   - N_win (48), threshold and min_plateau belong to frame detection (OFDM Sync Short), not to the CFO estimator.
   - You may also choose to enable or disable correction, use short-only or short+long estimation, and (in code) the peak-pair tolerance (64/63/65 samples).
   - Useful experimental knobs: injected CFO, number of symbols used for averaging, and 20 MHz versus 10 MHz sample rate.

5. THE DELAYED INPUT OF OFDM SYNC LONG
   - OFDM Sync Long has two inputs: input 0 is the undelayed sample stream used by the matched filter; input 1 is the same stream delayed by sync_length samples.
   - The matched filter must observe the whole preamble window (320 samples = short + long preamble) before d_frame_start is known.
   - By then the undelayed stream has advanced; the delayed copy keeps the first samples of the frame available, so the block can output the frame from its true start after the decision.
   - In wifi_rx.grc both the Delay block and the sync_length parameter are set by the same variable (320 samples = 4 OFDM symbols).

6. EFFECT OF CHANGING THE DELAY / WINDOW
   - The delay must equal sync_length. If delay < sync_length, the start of the frame (part of the LTS/preamble) has already left the buffer when copying starts: the FFT window is shifted, symbols are truncated, and decoding fails.
   - If delay > sync_length, the block outputs samples from before the detected frame start (noise or a previous frame): alignment is wrong and latency increases.
   - Changing the shared sync_length variable moves both together, preserving alignment, but:
     - Too small: the window may not contain the full long preamble or both LTF peaks, so symbol alignment or residual CFO estimation fails.
     - Too large: more latency and more processing; the extra samples are mostly data and add no synchronization information.
   - The delay is not the 16-sample autocorrelation lag (Week 2) nor the 64-sample LTF spacing (Week 4); it is a pipeline look-back buffer.

7. LIMITATIONS AND DISCUSSION POINTS
   - One CFO estimate per frame assumes the offset is constant over the frame; residual drift is handled later by pilot-based phase tracking (Week 5).
   - The short-preamble estimate has limited range and accuracy; the LTF refinement improves it but depends on correct symbol alignment.
   - Sign convention: the paper's df is the phase increment applied as exp(j n df); in code, Sync Short applies exp(-j d_freq_offset * n) while Sync Long applies exp(+j d_offset * d_freq_offset), so check the sign against the implementation.
