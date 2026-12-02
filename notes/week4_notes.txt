CDIG Week 4

1. LONG TRAINING SEQUENCE STRUCTURE
   - The long preamble is 160 samples: a 32-sample guard interval (half of the 64-sample pattern) followed by two full 64-sample LT copies.
   - Equivalently, the 64-sample pattern repeats 2.5 times: 0.5 (guard) + 1 + 1.
   - Together with the 160-sample short preamble, the total preamble is 320 samples (4 OFDM symbols).

2. MATCHED FILTER AND SYMBOL ALIGNMENT (EQ. 6)
   - OFDM Sync Long correlates the received samples s[n] with the known time-domain LT pattern LT[k] (64 taps):
     C[n] = sum_{k=0}^{63} s[n+k] * conj(LT[k]).
   - This is a matched filter: |C[n]| peaks when the 64-sample window aligns with an LT copy.
   - The search runs over n = 0 ... N_preamble, where N_preamble = 320 samples (short + long preamble).
   - NP = argmax3 C[n] returns the three largest peak indices (Eq. 6).
   - Three peaks appear because the 32-sample guard is a half LT copy (partial correlation) and the two full LT copies give two strong, narrow peaks; the two full peaks are 64 samples apart.
   - The code sorts the 320 correlation values, keeps the top candidates, and searches for a pair separated by 64 samples (63/65 are tolerated for sampling/CFO effects).

3. PEAK SELECTION AND EQ. 7
   - The latest peak max(NP) marks the start of the last full 64-sample LT copy.
   - The first data symbol (signal field) starts immediately after that copy:
     nP = max(NP) + 64. (Eq. 7)
   - nP is the start of the first data symbol including its 16-sample CP; the useful 64 samples begin at nP + 16.
   - Why +64: the matched-filter peak is at the beginning of the LT pattern, not at its end; one full LT length (64 samples) must be added to reach the next symbol.
   - Do not confuse this 64 with the 16-sample CP or the 16-sample STF lag.

4. CYCLIC PREFIX REMOVAL AND SYMBOL EXTRACTION (EQ. 8)
   - For each 80-sample OFDM symbol, discard the first 16 samples (CP) and keep the 64 useful samples:
     s <- (s[nP+16], ..., s[nP+79], s[nP+80+16], ..., s[nP+80+79], ...).
   - In the code, the COPY state copies the first 128 samples (the two full LTS copies, no CP) and then, for every 80-sample symbol, skips the first 16 samples and copies 64.
   - The paper's nP = max(NP) + 64 and the code's d_frame_start = min(peak) are equivalent bookkeeping: the code starts at the earlier LT copy and forwards both LTS symbols.
   - The block tags the first sample of the frame ("wifi_start") so downstream blocks know where the frame begins.

5. WHY MATCHED FILTERING HERE BUT NOT FOR FRAME DETECTION
   - Frame detection runs continuously on every incoming sample at 20 Msps, under a real-time constraint.
   - Autocorrelation uses lag 16 and one complex multiplication per sample; a 16-tap matched filter for the STF would need 16 complex multiplications per sample (paper footnote 3), and the 64-tap LTF filter needs 64.
   - Symbol alignment only processes the buffered 320-sample preamble of frames that were already detected; the duty cycle is tiny.
   - Alignment also needs very sharp, precise peaks (Figure 3), which the 64-tap matched filter provides; the autocorrelation plateau is only a coarse "frame present" indicator.
   - Trade-off: matched filtering is more robust and accurate but too expensive for continuous monitoring; autocorrelation is cheap but only suitable for detection.

6. STREAM TO VECTOR AND FFT
   - After Sync Long removes the CPs, its output is a scalar stream of 64 complex samples per OFDM symbol.
   - Stream to Vector (num_items = 64) groups 64 consecutive scalar samples into one vector item.
   - The FFT block (size 64) then transforms one OFDM symbol (one vector) at a time.
   - The vector length must be 64 because the FFT size is 64 and the equalizer expects 64 frequency bins (48 data + 4 pilot + DC + guard); using 80 would include the CP and mix adjacent symbols.
   - The vector is in the time domain; after the FFT, the 64 bins are in the frequency domain and the frame equalizer can remove DC/guard/pilots and equalize the 48 data subcarriers.

7. PRACTICAL NOTES AND COMMON PITFALLS
   - The peak spacing is also used to estimate residual CFO: the phase difference between the two LT peaks separated by 64 samples gives arg(peak1 * conj(peak2)) / 64.
   - The 32-sample long guard is why the LTS is "2.5 repetitions"; it is not a normal 16-sample CP.
   - If the matched filter finds fewer than two valid peaks (low SNR, truncated window, wrong sync_length), the frame start falls back to SYNC_LENGTH and the frame is misaligned.
   - The "three peaks" in Eq. 6 are not three data symbols; one is the partial correlation from the half-length guard.
   - Equation 7 gives the start of the CP of the first data symbol; Eq. 8 then removes that CP.
