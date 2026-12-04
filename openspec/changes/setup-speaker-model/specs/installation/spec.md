# Spec Delta

## MODIFIED Requirements

### Requirement: Models are downloaded at install

`clara setup` SHALL run the transcriber's warmup when the Whisper model is not downloaded, or when `DIARIZE` is `true` and the speaker model named by `DIARIZATION_MODEL` is not downloaded, so the models are downloaded once and later runs work offline. A failed warmup SHALL NOT fail setup or the install.

Verified by: manual

#### Scenario: Speaker model not accepted yet
- **WHEN** warmup fails because the gated diarization model can't be downloaded
- **THEN** the install finishes, saying transcription works with remote speakers as "Others"

#### Scenario: Speaker model after logging in
- **WHEN** the Whisper model is downloaded, the speaker model isn't, and the user has since accepted its terms and logged in, then runs `clara setup`
- **THEN** setup runs the warmup and the speaker model is downloaded

#### Scenario: Both models present
- **WHEN** both models are in the Hugging Face cache and the user runs `clara setup --environment`
- **THEN** no warmup runs
