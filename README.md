# AnkiChinese

Generate [Anki](https://apps.ankiweb.net/) flashcards using a bundled Chinese–English dictionary.
You can generate flashcards offline. Downloading uncached pronunciation audio requires internet access.
AnkiChinese reuses cached audio with an MP3 header. For tones 1–4, it tries Audio-CMN, Purple Culture, then CC-CEDICT TTS. For neutral tones, it tries CC-CEDICT TTS first, followed by Purple Culture. Regenerate or update your deck to pick up newly downloaded clips.

<div style="display:flex;">
  <table class="table">
    <tr>
      <td>
        <img src="media/文.gif" alt="Online Flashcard Demo" style="width:400px;">
      </td>
    </tr>
    <tr>
      <td class="caption">Online Flashcard</td>
    </tr>
  </table>

  <table class="table">
    <tr>
      <td>
        <img src="media/文.png" alt="Offline Flashcard Demo" style="width:400px;">
      </td>
    </tr>
    <tr>
      <td class="caption">Offline Flashcard</td>
    </tr>
  </table>
</div>

# Installation

    pip install ankichinese

# Usage

    ankichinese

    -h, --help                          Show help message and exit

    --export, -x {anki, csv, update}    Export mode (default: anki)
                                        anki: Generate new AnkiChinese deck
                                        csv: Generate a tab-separated .csv file
                                        update: Update existing deck
    --input, -i INPUT                   Input file with characters to make cards for (default: input.txt)
    --output, -o OUTPUT                 Name of output file (do not include extension)
                                        (default: ankichinese_output)

    --requests-at-once, -r NUM          Maximum concurrent audio downloads (default: 10)
    --requests-per-second, -rs NUM      Maximum audio downloads started per second (default: 5)

Each card includes up to five example words with their own definitions. The selection uses the bundled BCC dialogue counts and favors words with distinct spellings. When both written forms contain the card character, the example uses the simplified form. Character readings are ordered by estimated frequency using multi-domain word counts and dictionary pronunciations. Readings that differ only in capitalization share a lowercase heading. Ordinary meanings appear ahead of names with the same reading when ordinary uses account for more than half of the character's occurrences in the corpus. Standalone tokens count toward that majority without contributing to any pronunciation's frequency. Each character reading and example word gets up to three complete meanings. Character readings with only dictionary references show those on the answer side of writing cards. Writing prompts also omit Chinese characters from their clues. Cards still export when pronunciation audio is unavailable.

## Generate New AnkiChinese Deck

How to create an entirely new Anki deck with the name `ankichinese_output.apkg` in the current directory using custom AnkiChinese styling.

1. Create a UTF-8 `input.txt` with the characters you want to study.
2. Run `ankichinese -x anki`.
3. Open Anki and import `ankichinese_output.apkg`.

**Updating is Easy!**
Run `ankichinese -x anki` again with the characters you want in `input.txt`, then import the new `ankichinese_output.apkg` using Anki's options for updating matching notes.

You can also update the imported deck directly: keep Anki open with AnkiConnect installed, choose **Update** in the GUI or run `ankichinese -x update`, then select the deck and its `AnkiChinese` note type. Matching notes are updated in place, and new Hanzi are added to the deck.

## Update Existing (Non-AnkiChinese) Deck Without Losing Progress

1. Create `input.txt` with the characters whose cards you want to add or update.
2. Install the [AnkiConnect add-on](https://ankiweb.net/shared/info/2055492159) and leave Anki open.
3. Choose **Update** in the GUI, or run `ankichinese -x update` in the CLI.
4. Choose the deck and note type. AnkiChinese updates matching fields below; the note type must include `Hanzi`.

| Field Name      | Description                                  |
| --------------- | -------------------------------------------- |
| Hanzi           | Simplified character (**REQUIRED**)          |
| Traditional     | Forms that differ from `Hanzi`, separated by `、`, for example `發、髮` |
| Definition      | Meaning of character                         |
| Pinyin          | Readings ordered by estimated frequency |
| Examples        | Example words                                |
| Formation       | Origin / mnemonic for character              |
| HSK             | HSK 3.0 character recognition level          |
| Frequency Rank  | Character rank by frequency score            |
| Frequency Score | Estimated occurrences per million characters |
| Audio           | Audio file name (**required for audio**)     |

5. Choose whether to refresh cards for all Hanzi already in the deck. Review the update summary, then confirm. Matching notes are updated in place, new Hanzi get cards, and audio is uploaded to Anki.

# Tools Used

- Asynchronous I/O: [Asyncio](https://docs.python.org/3/library/asyncio.html)
- Limit concurrency: [Aiometer](https://github.com/florimondmanca/aiometer)
- Anki deck generation: [Genanki](https://github.com/kerrickstaley/genanki)
- Existing Anki collection updates: [AnkiConnect](https://github.com/ankicommunity/anki-desktop-addon-connect)
- Progress bars: [tqdm](https://github.com/tqdm/tqdm)
- GUI: [Tkinter](https://docs.python.org/3/library/tkinter.html)

# Credits

Definitions, pinyin, and example words come from the CC-CEDICT snapshot published by MDBG. If you share generated decks or CSVs, include the [dictionary data notice](src/AnkiChinese/data/dictionary-NOTICE.txt) with the export. The notice credits the contributors, links to the source and CC BY-SA 4.0 license, and describes how AnkiChinese formats the dictionary text.

AnkiChinese's application code is licensed under the [MIT License](LICENSE.txt).

Character formation notes: [Make Me a Hanzi dictionary snapshot](https://github.com/skishore/makemeahanzi/blob/bddc96d41bef78427ed0e034e9f7e31d71fd1b92/dictionary.txt), by Shaunak Kishore and contributors. The bundled dictionary data is licensed under LGPL-3.0-or-later. See the [upstream notice](src/AnkiChinese/data/makemeahanzi-COPYING.txt), [LGPLv3](src/AnkiChinese/data/makemeahanzi-LGPL.txt), and [GPLv3](src/AnkiChinese/data/makemeahanzi-GPL-3.0.txt).

HSK character recognition levels: [Official HSK syllabus](https://www.chinesetest.cn/HSK).

Stroke order diagrams:

- Online stroke order diagrams: [Hanzi Writer](https://hanziwriter.org/)
- Offline stroke order font: [Reinaert Albrecht](https://rtega.be/chmn/index.php?subpage=68)

Chinese audio:

- Mandarin syllable recordings: [Audio-CMN](https://github.com/hugolpz/audio-cmn), Chen Wang and Hugo Pierre Lopez, 2015, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Synthetic pronunciations: [CC-CEDICT TTS](https://github.com/cjhoward/cedict-tts), Christopher J. Howard, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
- Additional pronunciations: [Purple Culture](https://www.purpleculture.net/chinese_pinyin_chart/).
