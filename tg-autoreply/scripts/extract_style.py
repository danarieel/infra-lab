#!/usr/bin/env python3
"""Extract style examples from Telegram Desktop export."""

import argparse
import json
import random
import re
import sys
from pathlib import Path


# Patterns to filter out
URL_PATTERN = re.compile(r'https?://\S+|www\.\S+')
MENTION_PATTERN = re.compile(r'@\w+')
LONG_DIGITS_PATTERN = re.compile(r'\d{5,}')
EMOJI_PATTERN = re.compile(
    r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF\U00002700-\U000027BF\U0001F900-\U0001F9FF]'
)


def has_emoji(text: str) -> bool:
    """Check if text contains emojis."""
    return bool(EMOJI_PATTERN.search(text))


def has_link(text: str) -> bool:
    """Check if text contains links."""
    return bool(URL_PATTERN.search(text))


def has_long_digits(text: str) -> bool:
    """Check if text contains digit sequences longer than 4."""
    return bool(LONG_DIGITS_PATTERN.search(text))


def clean_text(text: str) -> str:
    """Clean message text."""
    if not text:
        return ""
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text.strip())
    return text


def extract_pairs(export_path: Path, me_name: str, exclude_ids: set[int]) -> list[dict]:
    """Extract reply pairs from Telegram export."""
    with open(export_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    chats = data.get('chats', {}).get('list', [])
    pairs = []
    
    for chat in chats:
        if chat.get('type') != 'personal_chat':
            continue
        
        chat_id = chat.get('id')
        if chat_id in exclude_ids:
            continue
        
        messages = chat.get('messages', [])
        if not messages:
            continue
        
        prev_msg = None
        for msg in messages:
            if msg.get('type') != 'message':
                continue
            
            from_name = msg.get('from', '')
            text = clean_text(msg.get('text', ''))
            
            if isinstance(text, list):
                # Handle formatted text (array of text entities)
                text_parts = []
                for part in text:
                    if isinstance(part, str):
                        text_parts.append(part)
                    elif isinstance(part, dict) and part.get('type') in ('plain', 'bold', 'italic', 'underline', 'strikethrough', 'code', 'link'):
                        text_parts.append(part.get('text', ''))
                text = clean_text(''.join(text_parts))
            
            if not text or len(text) < 3 or len(text) > 200:
                prev_msg = None
                continue
            
            # Skip messages with links, long digits, or emojis
            if has_link(text) or has_long_digits(text) or has_emoji(text):
                prev_msg = None
                continue
            
            is_me = from_name == me_name
            
            if prev_msg and not prev_msg['is_me'] and is_me:
                # Found a pair: other person -> me
                pairs.append({
                    "in": prev_msg['text'],
                    "out": text
                })
            
            prev_msg = {"text": text, "is_me": is_me}
    
    return pairs


def main():
    parser = argparse.ArgumentParser(description="Extract style examples from Telegram Desktop export")
    parser.add_argument("input", type=Path, help="Path to result.json from Telegram Desktop export")
    parser.add_argument("--me", required=True, help="Your name as it appears in Telegram")
    parser.add_argument("--exclude-ids", type=int, nargs="*", default=[], help="Chat IDs to exclude (friends/partner)")
    parser.add_argument("-o", "--output", type=Path, default=Path("data/style_examples.json"), help="Output file path")
    parser.add_argument("--max-pairs", type=int, default=300, help="Maximum pairs to keep")
    args = parser.parse_args()
    
    if not args.input.exists():
        print(f"Error: Input file not found: {args.input}")
        sys.exit(1)
    
    print(f"Loading export from {args.input}...")
    exclude_ids = set(args.exclude_ids)
    pairs = extract_pairs(args.input, args.me, exclude_ids)
    
    print(f"Found {len(pairs)} pairs")
    
    # Shuffle and limit
    random.shuffle(pairs)
    pairs = pairs[:args.max_pairs]
    
    # Ensure output directory exists
    args.output.parent.mkdir(parents=True, exist_ok=True)
    
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(pairs, f, ensure_ascii=False, indent=2)
    
    print(f"Saved {len(pairs)} pairs to {args.output}")
    
    # Print some examples
    if pairs:
        print("\nSample pairs:")
        for i, pair in enumerate(pairs[:5]):
            print(f"  {i+1}. «{pair['in']}» → «{pair['out']}»")


if __name__ == "__main__":
    main()