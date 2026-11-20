# hallucination-filter

## Purpose

Drop text that Whisper invents on noise or near-silence (it was trained on subtitles) before it reaches the transcript, without dropping things people really say.

## Requirements

### Requirement: Segments without words are skipped

The system SHALL skip, without logging, any transcribed segment that contains no word characters.

Verified by: none

#### Scenario: Punctuation-only segment
- **WHEN** Whisper returns a segment whose text is `...`
- **THEN** it does not appear in the transcript

### Requirement: Subtitle credits are always dropped

The system SHALL drop any segment whose text contains, case-insensitively, a subtitle-credit phrase (`amara.org`, "subtitles by", "subtitled by", "thanks for watching", "thank you for watching", "legendas pela comunidade", "legendado por", "obrigado por assistir", "obrigada por assistir"), whatever Whisper's confidence.

Verified by: unit, `HallucinationTest.test_subtitle_credits_are_always_dropped`

#### Scenario: Amara credit
- **WHEN** a segment reads "Legendas pela comunidade Amara.org"
- **THEN** it is dropped

### Requirement: Filler is dropped only over likely silence

The system SHALL drop a segment whose whole text, ignoring case and punctuation, is a filler phrase ("you", "thank you", "thanks", "bye", "obrigado", "obrigada", "tchau") only when Whisper's `no_speech_prob` is above 0.5. A longer sentence SHALL NOT be dropped for a high `no_speech_prob` alone.

Verified by: unit, `HallucinationTest.test_filler_is_dropped_only_when_probably_not_speech`, `test_real_sentences_survive_a_high_no_speech_prob`

#### Scenario: Filler over silence
- **WHEN** a segment reads "Obrigado." with `no_speech_prob` 0.8
- **THEN** it is dropped

#### Scenario: Filler actually said
- **WHEN** a segment reads "Obrigado." with `no_speech_prob` 0.1
- **THEN** it is kept

#### Scenario: Real sentence with high no-speech probability
- **WHEN** a segment reads "Vamos ver isso amanhã." with `no_speech_prob` 0.8
- **THEN** it is kept

### Requirement: Repetition loops are dropped

The system SHALL drop a segment whose `compression_ratio` is above 2.4.

Verified by: unit, `HallucinationTest.test_repetition_loops_are_dropped`

#### Scenario: Looping text
- **WHEN** a segment repeats the same phrase many times and has a compression ratio of 3.0
- **THEN** it is dropped

### Requirement: Low-confidence text is dropped

The system SHALL drop a segment whose `avg_logprob` is below -1.5.

Verified by: unit, `HallucinationTest.test_low_confidence_text_is_dropped`

#### Scenario: Invented sentence over noise
- **WHEN** a segment has `avg_logprob` -2.0
- **THEN** it is dropped

### Requirement: Sounds that are not words are dropped

The system SHALL drop a segment in which every word, ignoring case, punctuation and hyphens, is a non-word sound (mm, mmhmm, mhm, hmm, hm, uhhuh, uh, um, ah, eh, oh, hum, uhum, humhum).

Verified by: unit, `HallucinationTest.test_sounds_that_are_not_words_are_dropped`

#### Scenario: Backchannel noise
- **WHEN** a segment reads "Mm-hmm."
- **THEN** it is dropped

#### Scenario: A sound inside a sentence
- **WHEN** a segment reads "Hmm, I think so."
- **THEN** it is kept

### Requirement: Every drop is logged

The system SHALL write each dropped segment to `process.log` with its call timestamp, speaker and text, and a per-track count of dropped segments.

Verified by: none

#### Scenario: Reviewing an over-eager rule
- **WHEN** a segment is dropped by any rule above
- **THEN** `process.log` contains a line with "dropped likely hallucination", its timestamp and its text
