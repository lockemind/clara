# language-decision

## Purpose

Decide which language every speech chunk is transcribed in, so that calls that mix English and European Portuguese come out in the language that was actually spoken. Whisper's per-clip detection is unreliable on short clips (it leans towards English), so the decision is made per speaker over the whole call, not chunk by chunk.

## Requirements

### Requirement: Only configured languages are considered

The system SHALL limit language detection to the languages listed in `LANGS` (default `en,pt`), renormalising Whisper's probabilities over them. When `LANGS` lists a single language, the system SHALL transcribe every chunk in that language without running detection.

Verified by: none

#### Scenario: Portuguese misdetected as Spanish
- **WHEN** `LANGS` is `en,pt` and Whisper rates a chunk Spanish 0.6, Portuguese 0.3, English 0.1
- **THEN** the chunk's probabilities are Portuguese 0.75, English 0.25, and Spanish is never chosen

#### Scenario: Single configured language
- **WHEN** `LANGS` is `pt`
- **THEN** every chunk is transcribed as Portuguese and no detection runs

#### Scenario: No probability for any configured language
- **WHEN** Whisper gives zero probability to every language in `LANGS`
- **THEN** the configured languages are treated as equally likely

### Requirement: Short chunks do not vote

The system SHALL give chunks shorter than 2 s no say in the language decision; they take the language of the speech around them. Longer chunks SHALL count with a weight that grows with the square of their length, reaching full weight at 6 s.

Verified by: unit, `ChooseLanguagesTest.test_a_short_confident_english_reply_does_not_flip_portuguese_speech`, `test_short_chunks_at_the_start_follow_what_comes_next`

#### Scenario: Confident short English reply inside Portuguese speech
- **WHEN** a speaker has 10 s of Portuguese, then a 1 s clip rated 97% English, then 10 s of Portuguese
- **THEN** all three chunks are transcribed as Portuguese

#### Scenario: Short chunks at the start
- **WHEN** a speaker's first chunk is 1 s rated 90% English and the next is 10 s of clear Portuguese
- **THEN** both chunks are transcribed as Portuguese

### Requirement: One language sequence per speaker

The system SHALL choose, for each speaker separately, the language sequence over all their chunks that maximises the total weighted log-probability minus a cost of 1.5 per language switch. Different speakers on the same call MAY end up in different languages.

Verified by: unit, `ChooseLanguagesTest.test_takes_the_most_probable_language`, `test_a_long_stretch_in_the_other_language_switches`, `test_a_lasting_switch_is_followed`

#### Scenario: Clear single-language speech
- **WHEN** a speaker has one 10 s chunk rated 99.5% Portuguese
- **THEN** it is transcribed as Portuguese

#### Scenario: A long stretch in the other language
- **WHEN** a speaker has 10 s Portuguese, 12 s clear English, 10 s Portuguese
- **THEN** the chunks are transcribed as Portuguese, English, Portuguese

#### Scenario: A lasting switch
- **WHEN** a speaker has 10 s English followed by three 5 s chunks of clear Portuguese
- **THEN** the first chunk is English and the remaining three are Portuguese

#### Scenario: No chunks
- **WHEN** a speaker has no chunks
- **THEN** no languages are chosen

### Requirement: Each track has a main language

The system SHALL compute a main language for each track: the language with the highest total vote over all the track's chunks. Ties SHALL go to the first entry of `LANGS`.

Verified by: unit, `ChooseLanguagesTest.test_a_speaker_with_only_short_replies_follows_the_given_main_language`

#### Scenario: Nothing long enough to vote
- **WHEN** no chunk on the track is 2 s or longer and `LANGS` is `en,pt`
- **THEN** the main language is English, the first entry of `LANGS`

### Requirement: Speakers are anchored in the main language

The system SHALL treat every speaker's language sequence on a track as starting and ending in the track's main language, so a stray stretch at either end costs two switches.

Verified by: unit, `ChooseLanguagesTest.test_stray_english_at_the_edges_of_a_portuguese_track_is_not_followed`, `test_sustained_speech_overrides_the_given_main_language`

#### Scenario: Stray English at the edges
- **WHEN** a Portuguese track starts and ends with two 2.5 s clips rated 99% English around 20 s of clear Portuguese
- **THEN** every chunk is transcribed as Portuguese

#### Scenario: A speaker with only short replies
- **WHEN** a speaker says only clips under 2 s rated English, and the track's main language is Portuguese
- **THEN** all their chunks are transcribed as Portuguese

#### Scenario: Sustained speech overrides the anchor
- **WHEN** the main language is Portuguese but a speaker has three 10 s chunks of clear English
- **THEN** their chunks are transcribed as English
