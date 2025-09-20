import random
import string
import math
import re
from flask import Flask, render_template, request, jsonify, send_file, Response
from io import BytesIO

app = Flask(__name__)

def validate_words(words, size):
    """
    Validate the input words, removing duplicates (case-insensitive).
    
    Args:
        words (list): List of words to validate
        size (int): Size of the grid
    
    Returns:
        list: List of validated uppercase words, with duplicates removed
    """
    valid_words = []
    seen = set()
    
    for word in words:
        if not isinstance(word, str):
            continue
        word = word.upper().strip()
        if not word or not word.isalpha():
            continue
        if word.lower() in seen:
            continue
        if len(word) > size * 1.5:
            print(f"Warning: Word '{word}' (length {len(word)}) might be too long for the {size}x{size} grid.")
        valid_words.append(word)
        seen.add(word.lower())
    
    return valid_words

def create_word_search(words, size=15):
    """
    Generate a word search puzzle from a list of words, restricting diagonal placements to left-to-right.
    
    Args:
        words (list): List of words to include in the puzzle
        size (int): Size of the square grid (default 15x15)
    
    Returns:
        tuple: (grid (list): 2D list representing the puzzle, word_positions (dict): word to list of (row, col) positions)
    """
    if size < 1:
        raise ValueError("Grid size must be a positive integer.")
    
    grid = [[None for _ in range(size)] for _ in range(size)]
    # Directions: horizontal, vertical, and left-to-right diagonals only
    directions = [
        (0, 1),   # right
        (0, -1),  # left
        (1, 0),   # down
        (-1, 0),  # up
        (1, 1),   # down-right (left-to-right diagonal)
        (-1, -1)  # up-right (left-to-right diagonal)
    ]
    
    word_positions = {}
    
    def can_place_word(word, row, col, dr, dc):
        for i in range(len(word)):
            r, c = row + i * dr, col + i * dc
            if not (0 <= r < size and 0 <= c < size):
                return False
            if grid[r][c] is not None and grid[r][c] != word[i]:
                return False
        return True
    
    def place_word(word, row, col, dr, dc):
        positions = []
        # Reverse word for (-1, -1) to ensure left-to-right reading from bottom-left to top-right
        word_to_place = word if dr == 1 else word[::-1] if dr == -1 and dc == -1 else word
        for i in range(len(word_to_place)):
            r, c = row + i * dr, col + i * dc
            grid[r][c] = word_to_place[i]
            positions.append((r, c))
        return positions
    
    for word in words:
        placed = False
        attempts = 0
        max_attempts = 100
        while not placed and attempts < max_attempts:
            row = random.randint(0, size - 1)
            col = random.randint(0, size - 1)
            direction = random.choice(directions)
            dr, dc = direction
            if can_place_word(word, row, col, dr, dc):
                positions = place_word(word, row, col, dr, dc)
                word_positions[word] = positions
                placed = True
            attempts += 1
    
    for i in range(size):
        for j in range(size):
            if grid[i][j] is None:
                grid[i][j] = random.choice(string.ascii_uppercase)
    
    return grid, word_positions

def wrap_text(text, max_chars=40):
    """
    Wrap a text string into multiple lines based on a maximum character count.
    
    Args:
        text (str): The text to wrap
        max_chars (int): Maximum characters per line (approximate)
    
    Returns:
        list: List of wrapped lines
    """
    words = text.split()
    lines = []
    current_line = []
    current_length = 0
    
    for word in words:
        word_length = len(word)
        if current_length + word_length + (1 if current_line else 0) <= max_chars:
            current_line.append(word)
            current_length += word_length + (1 if current_line else 0)
        else:
            if current_line:
                lines.append(" ".join(current_line))
                current_line = [word]
                current_length = word_length
            else:
                while word_length > max_chars:
                    lines.append(word[:max_chars])
                    word = word[max_chars:]
                    word_length = len(word)
                current_line = [word]
                current_length = word_length
    
    if current_line:
        lines.append(" ".join(current_line))
    
    return lines

def generate_svg(grid, validated_words, verse_ref, verse_lines, highlight_positions=None):
    """
    Generate SVG content for the word search puzzle.
    
    Args:
        grid (list): 2D list of the grid
        validated_words (list): List of validated words to display
        verse_ref (str): Verse reference (e.g., John 3:16)
        verse_lines (list): List of verse text lines
        highlight_positions (set): Set of (row, col) tuples to highlight (for solution)
    
    Returns:
        str: SVG content
    """
    title_lines = [verse_ref] + (verse_lines if verse_lines else ["Word Search"])
    
    wrapped_title_lines = []
    for line in title_lines:
        wrapped_title_lines.extend(wrap_text(line, max_chars=40))
    
    size = len(grid)
    dpi = 96
    width = 8.5 * dpi  # Fixed width at 8.5 inches
    margin = 0.5 * dpi
    title_line_height = 0.3 * dpi
    verse_text_height = 0.24 * dpi
    title_height = title_line_height + (len(wrapped_title_lines) - 1) * verse_text_height if wrapped_title_lines else title_line_height
    title_grid_padding = 0.25 * dpi
    word_line_height = 0.25 * dpi
    grid_words_padding = 0.25 * dpi
    
    num_words = len(validated_words)
    max_columns = min(3, max(1, math.ceil(math.sqrt(num_words))))
    words_per_column = math.ceil(num_words / max_columns)
    words_height = words_per_column * word_line_height
    
    # Calculate available width and ensure grid fits
    available_width = width - 2 * margin
    cell_size = available_width / size  # Ensure grid fits within available width
    grid_width = cell_size * size
    grid_height = cell_size * size  # Maintain square cells
    height = grid_height + 2 * margin + title_height + title_grid_padding + grid_words_padding + words_height
    
    svg = f'''<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">
    <style>
        text {{ font-family: Arial, sans-serif; }}
    </style>
    <rect x="0" y="0" width="{width}" height="{height}" fill="white"/>
'''
    
    for i, title_line in enumerate(wrapped_title_lines):
        y_pos = margin + (i * verse_text_height if i > 0 else 0) + title_line_height
        font_size = title_line_height if i == 0 else verse_text_height
        font_weight = "bold" if i == 0 else "normal"
        svg += f'''<text x="{width / 2}" y="{y_pos}" text-anchor="middle" 
                  font-size="{font_size}" font-weight="{font_weight}" fill="black">{title_line}</text>'''
    
    if highlight_positions is None:
        highlight_positions = set()
    
    for i in range(size):
        for j in range(size):
            x = margin + j * cell_size
            y = margin + title_height + title_grid_padding + i * cell_size
            fill_color = "lightyellow" if (i, j) in highlight_positions else "white"
            
            # Ensure rect aligns with grid boundaries
            svg += f'''<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" 
                       fill="{fill_color}" stroke="none"/>'''
            
            letter = grid[i][j]
            text_x = x + cell_size / 2
            text_y = y + cell_size / 2 + cell_size / 6  # Adjusted for better centering
            text_color = "darkred" if (i, j) in highlight_positions else "black"
            font_size = cell_size * 0.6
            
            svg += f'''<text x="{text_x}" y="{text_y}" text-anchor="middle" 
                       font-size="{font_size}" font-weight="bold" fill="{text_color}">{letter}</text>'''
    
    column_width = grid_width / max_columns
    for col in range(max_columns):
        start_idx = col * words_per_column
        end_idx = min((col + 1) * words_per_column, num_words)
        for row, word_idx in enumerate(range(start_idx, end_idx)):
            word = validated_words[word_idx]
            x_pos = margin + (col + 0.5) * column_width
            y_pos = margin + title_height + title_grid_padding + grid_height + grid_words_padding + (row + 1) * word_line_height
            svg += f'''<text x="{x_pos}" y="{y_pos}" 
                      text-anchor="middle" font-size="{0.2 * dpi}" fill="black">{word}</text>'''
    
    svg += '</svg>'
    return svg

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/select_words', methods=['POST'])
def select_words():
    book = request.form.get('book', '').strip()
    chapter = request.form.get('chapter', '').strip()
    verse_num = request.form.get('verse', '').strip()
    verse_text = request.form.get('verse_text', '').strip()
    
    if not verse_text:
        return render_template('index.html', error="Please enter the verse text.")
    
    verse_ref = f"{book} {chapter}:{verse_num}".strip()
    if not verse_ref or verse_ref == ':':
        verse_ref = "Word Search"
    
    verse_lines = verse_text.split('\n')
    
    words = re.findall(r'\b[a-zA-Z]+\b', verse_text.upper())
    if book.strip():
        words.insert(0, book.upper())
    validated_words = validate_words(words, size=15)
    
    if not validated_words:
        return render_template('index.html', error="No valid words found in the verse text or book name.")
    
    return render_template('select_words.html', verse_ref=verse_ref, verse_lines=verse_lines, words=validated_words)

@app.route('/generate_svg', methods=['POST'])
def generate_svg_route():
    selected_words = request.json.get('selected_words', [])
    verse_ref = request.json.get('verse_ref', '')
    verse_lines = request.json.get('verse_lines', [])
    
    if not selected_words:
        return jsonify({'svg': '', 'error': 'Please select at least one word.'})
    
    grid, word_positions = create_word_search(selected_words, size=15)
    all_positions = set()
    for positions in word_positions.values():
        all_positions.update(positions)
    solution_svg = generate_svg(grid, selected_words, verse_ref, verse_lines, all_positions)
    
    return jsonify({'svg': solution_svg})

@app.route('/download/<filename>')
def download(filename):
    selected_words = request.args.getlist('words')
    verse_ref = request.args.get('verse_ref', '')
    verse_lines = request.args.get('verse_lines', '').strip().split('\n')
    
    if not selected_words:
        return "No words selected.", 400
    
    grid, word_positions = create_word_search(selected_words, size=15)
    all_positions = set()
    if filename == 'solution.svg':
        for positions in word_positions.values():
            all_positions.update(positions)
        svg_content = generate_svg(grid, selected_words, verse_ref, verse_lines, all_positions)
    else:
        svg_content = generate_svg(grid, selected_words, verse_ref, verse_lines)
    
    svg_bytes = svg_content.encode('utf-8')
    svg_io = BytesIO(svg_bytes)
    svg_io.seek(0)
    return send_file(svg_io, mimetype='image/svg+xml', as_attachment=True, download_name=filename)

@app.route('/print/<filename>')
def print_svg(filename):
    selected_words = request.args.getlist('words')
    verse_ref = request.args.get('verse_ref', '')
    verse_lines = request.args.get('verse_lines', '').strip().split('\n')
    
    if not selected_words:
        return "No words selected.", 400
    
    grid, word_positions = create_word_search(selected_words, size=15)
    all_positions = set()
    if filename == 'solution.svg':
        for positions in word_positions.values():
            all_positions.update(positions)
        svg_content = generate_svg(grid, selected_words, verse_ref, verse_lines, all_positions)
    else:
        svg_content = generate_svg(grid, selected_words, verse_ref, verse_lines)
    
    return Response(svg_content, mimetype='image/svg+xml')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)