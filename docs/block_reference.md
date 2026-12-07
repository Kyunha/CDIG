## Source & Front-End

* **`iio_pluto_source`**: Streams live complex baseband samples (`fc32`, 8 bytes/sample) at 20 MSps across 2.412–2.472 GHz (Channels 1–13) with 60 dB manual RF gain, quadrature and DC offset corrections, `Auto` filter, and a `32768 * 3` sample buffer. The Pluto is a USB 2.0 device, so a 20 MSps stream exceeds the link and drops samples; expect ~3–5 MSps delivered.
* **`blocks_file_source`**: Replaces the Pluto source when `--iq FILE` is used, reading headerless interleaved `fc32` samples for offline replay (supports `--repeat`).

## Frame Detection

* **`blocks_delay` (16)**: Delays the complex stream by 16 samples (one short-preamble repetition) and feeds both the conjugate block and `ieee802_11_sync_short`.
* **`blocks_conjugate_cc`**: Takes the complex conjugate of the 16-sample delayed stream ($y[n] = \text{conj}(x[n])$).
* **`blocks_multiply_xx`**: Multiplies the direct stream by the conjugated delayed stream ($y[n] = s[n] \cdot \text{conj}(s[n - 16])$) to capture correlation magnitude and frequency-offset phase.
* **`blocks_moving_average_xx` (48, complex)**: Sums the last 48 autocorrelation products ($a[n]$) with `scale = 1` to smooth noise while preserving plateau edges.
* **`blocks_complex_to_mag`**: Outputs the magnitude $\vert{}a[n]\vert{}$ of the complex correlation sum.
* **`blocks_complex_to_mag_squared`**: Computes the instantaneous sample power $\vert{}s[n]\vert{}^2$ of the direct stream.
* **`blocks_moving_average_xx` (64, float)**: Sums instantaneous power over 64 samples ($p[n]$) with `scale = 1` to measure received energy across the correlation window plus lag.
* **`blocks_divide_xx`**: Divides $\vert{}a[n]\vert{}$ by $p[n]$ to output the normalized autocorrelation $c[n]$, which rises toward `1.0` during the short preamble and stays near `0` during noise.
* **`qtgui_time_sink_x`**: Plots $c[n]$ in the GUI to inspect thresholds and plateaus.

## Frame Detection & Coarse CFO

* **`ieee802_11_sync_short`**: Acts as a sample gate. When $c[n] > 0.56$ (`threshold`) for 2 consecutive samples (`min_plateau`), it switches from `SEARCH` to `COPY` and forwards up to `43200` samples (540 OFDM symbols). Estimates coarse CFO ($\Delta f = \arg(a[n]) / 16$), attaches a `wifi_start` tag, and derotates the stream. Can retrigger on back-to-back frames after `480` samples (`MIN_GAP`).

## Symbol Alignment & Residual CFO

* **`blocks_delay` (320)**: Delays the `sync_short` output by 320 samples so `sync_long` can observe the full preamble before outputting from the true frame start.
* **`ieee802_11_sync_long`**: Cross-correlates against the known 64-sample long-training pattern (`LT[k]`) to find two peaks spaced by $64 \pm 1$ samples. Estimates residual CFO ($\Delta f_{\text{residual}} = \arg(\text{peak}_1 \cdot \text{peak}_2^*) / \text{peak\_spacing}$), applies total CFO correction, attaches `wifi_start`, outputs the two 64-sample long-training symbols, and strips the 16-sample cyclic prefix from all following 80-sample OFDM symbols.

## FFT & Vectorization

* **`blocks_stream_to_vector` (64)**: Groups 64 consecutive complex samples into one vector representing a single OFDM symbol.
* **`fft_vxx` (64)**: Runs a forward, rectangular-windowed, shifted 64-point FFT (centering DC) to produce 48 data, 4 pilot, 1 DC, and 11 guard subcarriers.

## Equalization & Signal Field

* **`ieee802_11_frame_equalizer`**: Resets on `wifi_start`. Uses Symbols 0–1 (long-training symbols) for Least Squares channel estimation, tracks phase and sampling-offset errors via pilots (indices 11, 25, 39, 53), and decodes Symbol 2 (BPSK 1/2 SIGNAL field) internally to get frame length and modulation. Outputs 48 constellation decision bytes per payload symbol and attaches PHY metadata (`frame bytes`, `encoding`, `snr`, `csi`, frequency offsets).

## MAC Decoding & Parsing

* **`ieee802_11_decode_mac`**: Reads `frame bytes` and `encoding` tags, demaps constellation decisions into bits, deinterleaves, Viterbi-decodes, descrambles using the service-field seed, checks the 4-byte CRC-32 FCS, and outputs valid frames as PDUs (`dlt = 105`). All eight 802.11g encodings are supported, including QAM16/QAM64; the paper's reported results are PSK-only.
* **`ieee802_11_parse_mac`**: Reads the MAC header to extract frame type/subtype, duration, addresses 1–3, sequence number, and SSID, then prints a summary.

## Output & Diagnostics

* **`blocks_message_debug`**: Prints PDU metadata and payload text to the console.
* **`blocks_probe_rate` + `epy_rate_adapter` + `blocks_msgpair_to_var`**: Taps the Pluto source. The probe emits `(name, {rate_now, rate_avg})`; the embedded `epy_rate_adapter` extracts `rate_avg` and emits a simple pair, which `blocks_msgpair_to_var` stores for the **Pluto input** QT GUI Label (delivered MSps and estimated drop percentage).
* **`blocks_msg_meta_to_pair` (encoding) + `blocks_msgpair_to_var`**: Reads the `encoding` metadata directly from the `parse_mac` PDU and updates the **Last PHY** QT GUI Label (BPSK/QPSK/QAM16/QAM64). The CLI additionally prints per-encoding counts and mean SNR.
* **`foo_wireshark_connector`**: Prepends PCAP global and radiotap headers (`dlt = 127`). The radiotap header carries the configured centre frequency (e.g. `2412` MHz for channel 1) with 2.4 GHz/OFDM channel flags, maps `encoding` to the data rate, and writes the PHY `snr` as a signed, clamped dBm-like signal value (it is an SNR-derived figure, not a calibrated RSSI) to form a PCAP byte stream. PCAP timestamps use the `frame_sample` metadata (absolute input sample index) divided by the configured sample rate when `use_sample_time` is enabled, so airtime spacing survives fast offline replay; live captures disable it and use host wall-clock time because dropped USB samples are not represented in the index. `gr-foo` is patched by `environment/patches/gr-foo-radiotap.patch` and `gr-ieee802-11` by `environment/patches/gr-ieee802-11-timestamps.patch` to provide this behaviour.
* **`blocks_file_sink`**: Writes the unbuffered PCAP byte stream directly to `data/captures/wifi.pcap`; the GRC flowgraph creates the capture directory automatically.
* **`pdu_pdu_to_tagged_stream` & `qtgui_const_sink_x**`: Diagnostic GUI branch that converts equalized symbol vectors into a tagged stream for constellation plotting.