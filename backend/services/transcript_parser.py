"""Transcript parser supporting .txt, .md, and pasted meeting transcripts."""

import re
from dataclasses import dataclass


@dataclass
class ParsedSegment:
    segment_index: int
    speaker: str
    timestamp: str
    content: str


# Pattern 1: [00:01:23] 张三: 内容  or  (00:01:23) 张三：内容  or  00:01:23 张三: 内容
_TS_SPEAKER_RE = re.compile(
    r"^\s*[\[\(]?(\d{1,2}:\d{2}(?::\d{2})?)[\]\)]?\s+([^:：\-\s][^:：]{0,30}?)\s*[:：]\s*(.+?)\s*$"
)
# Pattern 2: 张三 (00:01:23): 内容  or  张三 [00:01:23]：内容
_SPEAKER_TS_RE = re.compile(
    r"^\s*([^:：\[\(\s][^:：\[\(]{0,30}?)\s*[\[\(](\d{1,2}:\d{2}(?::\d{2})?)[\]\)]\s*[:：]\s*(.+?)\s*$"
)
# Pattern 3: [00:01:23] 内容 (no explicit speaker)
_TS_ONLY_RE = re.compile(
    r"^\s*[\[\(]?(\d{1,2}:\d{2}(?::\d{2})?)[\]\)]?\s+(.+?)\s*$"
)
# Pattern 4: 张三: 内容  or  **张三**: 内容
_SPEAKER_ONLY_RE = re.compile(
    r"^\s*\*{0,2}([^:：\*]{1,24}?)\*{0,2}\s*[:：]\s*(.+?)\s*$"
)


def _normalize_ts(ts: str | None, fallback_idx: int) -> str:
    if not ts:
        total_seconds = (fallback_idx - 1) * 45
        mins, secs = divmod(total_seconds, 60)
        hours, mins = divmod(mins, 60)
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    parts = ts.split(":")
    if len(parts) == 2:
        return f"00:{int(parts[0]):02d}:{int(parts[1]):02d}"
    if len(parts) == 3:
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}:{int(parts[2]):02d}"
    return ts


def parse_transcript(raw_text: str) -> list[ParsedSegment]:
    """Parse raw transcript text into 1-based timestamped speaker segments."""
    segments: list[ParsedSegment] = []
    lines = [line.strip() for line in raw_text.splitlines()]

    for line in lines:
        if not line:
            continue
        # Skip pure markdown headings or horizontal rules unless they contain real speech
        if line.startswith("#") or set(line) <= {"-", "=", "*"}:
            continue
        # Strip leading markdown list bullet if present
        cleaned = re.sub(r"^[-*•]\s+", "", line).strip()
        if not cleaned:
            continue

        idx = len(segments) + 1
        m1 = _TS_SPEAKER_RE.match(cleaned)
        if m1:
            ts, speaker, content = m1.groups()
            segments.append(
                ParsedSegment(
                    segment_index=idx,
                    speaker=speaker.strip(),
                    timestamp=_normalize_ts(ts, idx),
                    content=content.strip(),
                )
            )
            continue

        m2 = _SPEAKER_TS_RE.match(cleaned)
        if m2:
            speaker, ts, content = m2.groups()
            segments.append(
                ParsedSegment(
                    segment_index=idx,
                    speaker=speaker.strip(),
                    timestamp=_normalize_ts(ts, idx),
                    content=content.strip(),
                )
            )
            continue

        m3 = _TS_ONLY_RE.match(cleaned)
        if m3:
            ts, content = m3.groups()
            segments.append(
                ParsedSegment(
                    segment_index=idx,
                    speaker="参会人",
                    timestamp=_normalize_ts(ts, idx),
                    content=content.strip(),
                )
            )
            continue

        m4 = _SPEAKER_ONLY_RE.match(cleaned)
        if m4:
            speaker, content = m4.groups()
            # Avoid matching URLs like https://...
            if not speaker.lower().startswith(("http", "https")):
                segments.append(
                    ParsedSegment(
                        segment_index=idx,
                        speaker=speaker.strip(),
                        timestamp=_normalize_ts(None, idx),
                        content=content.strip(),
                    )
                )
                continue

        # Fallback: treat as standalone statement or append? Keep as numbered segment for accurate citation.
        segments.append(
            ParsedSegment(
                segment_index=idx,
                speaker="参会人",
                timestamp=_normalize_ts(None, idx),
                content=cleaned,
            )
        )

    return segments
