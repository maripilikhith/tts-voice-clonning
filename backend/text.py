"""Conservative sentence boundaries, retaining paragraph identity for retries."""
import re
import unicodedata
import regex

ABBREVIATIONS = re.compile(r'\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|e\.g|i\.e)\.$', re.I)


def apply_pronunciations(script, rules):
    """Literal, case-sensitive, whole-word replacements in a single pass.

    Unicode letters and marks count as part of a word, including Indic vowel
    signs. Longest phrases win; replacement text never triggers another rule.
    """
    script = unicodedata.normalize('NFC', script)
    mapping = {unicodedata.normalize('NFC', r['written'].strip()):
               unicodedata.normalize('NFC', r['spoken'].strip()) for r in rules}
    if not mapping:
        return script
    if '' in mapping or any(not value for value in mapping.values()):
        raise ValueError('Each pronunciation needs both written and spoken text.')
    pattern = r'(?<![\p{L}\p{M}\p{N}_])(?:' + '|'.join(regex.escape(k)
        for k in sorted(mapping, key=len, reverse=True)) + r')(?![\p{L}\p{M}\p{N}_])'
    return regex.sub(pattern, lambda match: mapping[match.group()], script)


def split_script(script, limit=260):
    script = unicodedata.normalize('NFC', script).replace('\r\n', '\n').replace('\r', '\n')
    paragraphs = [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*\n', script) if p.strip()]
    chunks = []
    for paragraph, text in enumerate(paragraphs):
        sentences, start = [], 0
        for match in re.finditer(r'[.!?\u0964\u0965]["\u201d\u2019\']?(?=\s|$)', text):
            candidate = text[start:match.end()]
            if ABBREVIATIONS.search(candidate) or re.search(r'\b[A-Z]\.$', candidate):
                continue
            sentences.append(candidate.strip())
            start = match.end()
        if text[start:].strip():
            sentences.append(text[start:].strip())
        for sentence in sentences:
            # A sentence per chunk makes the user-selected sentence pause exact.
            # Oversized sentences split at whitespace without losing characters.
            parts = []
            while len(sentence) > limit:
                boundary = sentence.rfind(' ', 0, limit + 1)
                if boundary < 1:
                    # Never separate Telugu vowel signs, viramas or conjuncts.
                    boundaries = [m.end() for m in regex.finditer(r'\X', sentence)]
                    boundary = max((end for end in boundaries if end <= limit), default=boundaries[0])
                parts.append(sentence[:boundary].strip())
                sentence = sentence[boundary:].strip()
            if sentence:
                parts.append(sentence)
            for index, part in enumerate(parts):
                chunks.append({'text': part, 'paragraph': paragraph, 'sentence_end': index == len(parts)-1})
        if chunks:
            chunks[-1]['paragraph_end'] = True
    for index, chunk in enumerate(chunks):
        chunk.update(index=index, status='pending', duration=None, error=None)
    return chunks
