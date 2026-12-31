# Air7 Pro vendor static observations

Method: inspect installed vendor APK DEX metadata, selected Dalvik instructions and model configuration locally; no vendor code, binary, personal profile or raw capture is included here. No runtime behavior has been tested with the target hardware.

## Confirmed in the examined APK
- Product configuration for 064C12 identifies standard settings/notification paths over SPP and exposes sound configuration, Golden Sound, spatial/3D, high-resolution and dynamic sound items.
- Golden Sound result logic uses six frequency anchors, 80, 250, 1200, 2400, 4800 and 10000 Hz. Distinct data retrieval paths exist for hearing-test and ear-scan filter results. The app tracks per-ear data and sampling frequency. This corroborates existing QuickBuds protocol documentation, but filter availability on Air7 Pro remains unverified.
- Custom EQ initialises with a six-bin default array 62, 250, 1000, 4000, 8000, 16000 Hz. It can override the array from model-specific configuration. The bundled 064C12 entry has no explicit custom EQ frequency override. The user's report of 5000 Hz for the fifth band must be reconciled against actual device packets or current vendor UI; do not force either value based solely on these observations.
- The headset spatial path queries settings/status and supports device-specific conflict checks for high-resolution and virtual bass. No evidence here establishes access to HRTF coefficients or acoustic phase.
- A general Airoha PEQ native library exists and exports filter coefficient and frequency-response functions, but the model's config identifies a different vendor path. Library presence alone does not establish that this model uses it.
- No verified conversion from dynamic sound levels into frequency bands or dB has been established.

## Next evidence
Capture the vendor session on target hardware, opening the existing hearing profile and audio settings without creating a new profile. Separately compare QuickBuds dev tools packet export. Record firmware, exact EQ labels and profile level readings, and distinguish protocol setting values from calculated magnitude response or external measurement.

No firmware modifications, no injection, no undocumented commands. Do not commit proprietary APKs or personal hearing data.
