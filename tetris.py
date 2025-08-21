"""
Green Themed Tetris Game
=========================

This module implements a playable Tetris clone using the ``pygame``
library.  The entire game is styled in shades of green.  To run the
game, install ``pygame`` and execute this script with Python 3.

Example:

    python3 tetris.py

The controls are listed in the accompanying README file.
"""

import pygame
import random
from dataclasses import dataclass
from typing import Dict, List, Tuple


# -----------------------------------------------------------------------------
# Configuration constants

BLOCK_SIZE = 30  # Size of each square block in pixels
COLUMNS = 10     # Width of the playing board
ROWS = 20        # Height of the playing board

# Screen dimensions (we include extra space on the right for next piece / score)
PLAY_WIDTH = COLUMNS * BLOCK_SIZE
PLAY_HEIGHT = ROWS * BLOCK_SIZE
SIDE_PANEL_WIDTH = 200

WINDOW_WIDTH = PLAY_WIDTH + SIDE_PANEL_WIDTH
WINDOW_HEIGHT = PLAY_HEIGHT

FPS = 60  # frames per second for the game loop

# Colour palette (different shades of green)
GREEN_SHADES: List[Tuple[int, int, int]] = [
    (0, 255, 0),     # bright green
    (0, 220, 0),     # lime green
    (0, 190, 0),     # medium green
    (0, 160, 0),     # forest green
    (20, 180, 20),   # light forest
    (0, 140, 70),    # teal green
    (50, 205, 50),   # spring green
]

BACKGROUND_COLOR = (10, 30, 10)  # dark green background for playing area
GRID_LINE_COLOR = (20, 50, 20)  # subtle grid lines
TEXT_COLOR = (200, 255, 200)  # pale green for text


# Shape formats define each tetromino in terms of its rotations.  Each shape
# representation is a list of strings where '0' represents a filled block and
# '.' represents empty space.  The grid is 5x5 for ease of rotation.
SHAPES: List[List[str]] = [
    # S shape
    ['.....',
     '.....',
     '..00.',
     '.00..',
     '.....'],
    # Z shape
    ['.....',
     '.....',
     '.00..',
     '..00.',
     '.....'],
    # I shape
    ['..0..',
     '..0..',
     '..0..',
     '..0..',
     '.....'],
    # O shape
    ['.....',
     '.....',
     '.00..',
     '.00..',
     '.....'],
    # J shape
    ['.....',
     '.0...',
     '.000.',
     '.....',
     '.....'],
    # L shape
    ['.....',
     '...0.',
     '.000.',
     '.....',
     '.....'],
    # T shape
    ['.....',
     '..0..',
     '.000.',
     '.....',
     '.....'],
]

# Each shape can rotate, but rather than computing rotations dynamically, we
# define rotation variants.  The number of rotations for each shape varies.
# We'll generate these in ``create_rotations``.


def create_rotations(shape_format: List[str]) -> List[List[str]]:
    """Generate all four rotation states for a shape.

    The shape format is a 5x5 grid represented as a list of strings.  Rotation
    is performed around the centre of the grid.  We return a list of 5x5
    patterns, one for each 90° clockwise rotation.
    """
    rotations: List[List[str]] = []
    current = [list(row) for row in shape_format]
    for _ in range(4):
        rotations.append([''.join(row) for row in current])
        # Rotate 90° clockwise: transpose and reverse rows
        transposed = list(zip(*current[::-1]))
        current = [list(row) for row in transposed]
    return rotations


def build_shape_rotations() -> List[List[List[str]]]:
    """Return a list containing rotation variants for each shape in SHAPES."""
    return [create_rotations(shape) for shape in SHAPES]


SHAPE_ROTATIONS = build_shape_rotations()


@dataclass
class Piece:
    """Class representing a falling Tetris piece."""

    x: int
    y: int
    rotation: int
    shape_index: int

    @property
    def shape(self) -> List[str]:
        return SHAPE_ROTATIONS[self.shape_index][self.rotation % len(SHAPE_ROTATIONS[self.shape_index])]

    @property
    def colour(self) -> Tuple[int, int, int]:
        # Colour is chosen based on shape index
        return GREEN_SHADES[self.shape_index]


def create_grid(locked: Dict[Tuple[int, int], Tuple[int, int, int]]) -> List[List[Tuple[int, int, int]]]:
    """Create a 2D grid representing the game board.

    ``locked`` maps positions (column, row) to their colour.  Empty spaces
    contain the background colour for the playing area.
    """
    grid: List[List[Tuple[int, int, int]]] = [[BACKGROUND_COLOR for _ in range(COLUMNS)] for _ in range(ROWS)]
    for (col, row), colour in locked.items():
        if row >= 0:
            grid[row][col] = colour
    return grid


def convert_shape_format(piece: Piece) -> List[Tuple[int, int]]:
    """Convert the piece's current rotation into coordinates on the board.

    Returns a list of (column, row) tuples corresponding to the squares
    occupied by the piece.
    """
    positions: List[Tuple[int, int]] = []
    format_grid = piece.shape
    for i, line in enumerate(format_grid):
        for j, cell in enumerate(line):
            if cell == '0':
                positions.append((piece.x + j - 2, piece.y + i - 2))
    return positions


def valid_space(piece: Piece, grid: List[List[Tuple[int, int, int]]]) -> bool:
    """Check if the piece can occupy its current position on the grid."""
    accepted_positions = [(col, row) for row in range(ROWS) for col in range(COLUMNS) if grid[row][col] == BACKGROUND_COLOR]
    formatted = convert_shape_format(piece)
    for pos in formatted:
        if pos not in accepted_positions:
            if pos[1] > -1:
                return False
    return True


def check_lost(positions: Dict[Tuple[int, int], Tuple[int, int, int]]) -> bool:
    """Return True if any locked positions are above the board (game over)."""
    for (_, y) in positions.keys():
        if y < 0:
            return True
    return False


def clear_rows(grid: List[List[Tuple[int, int, int]]], locked: Dict[Tuple[int, int], Tuple[int, int, int]]) -> int:
    """Check for and clear completed rows.

    Returns the number of cleared rows.  Also updates ``locked`` positions to
    reflect the removal of those rows.
    """
    cleared = 0
    # Iterate from the bottom row upwards
    for i in range(ROWS - 1, -1, -1):
        row = grid[i]
        if BACKGROUND_COLOR not in row:
            cleared += 1
            # Remove all blocks in the completed row from locked
            for j in range(COLUMNS):
                locked.pop((j, i), None)
            # Move all rows above down by one
            for (x, y) in sorted(list(locked.keys()), key=lambda p: p[1]):
                if y < i:
                    colour = locked.pop((x, y))
                    locked[(x, y + 1)] = colour
    return cleared


def get_random_piece() -> Piece:
    """Return a new Piece at the top of the board."""
    shape_index = random.randrange(len(SHAPE_ROTATIONS))
    return Piece(x=COLUMNS // 2 - 2, y=-2, rotation=0, shape_index=shape_index)


def draw_text_middle(surface: pygame.Surface, text: str, size: int, colour: Tuple[int, int, int], x: int, y: int) -> None:
    """Render ``text`` centred at (x, y) on ``surface`` with given font size."""
    font = pygame.font.SysFont('comicsans', size, bold=True)
    label = font.render(text, True, colour)
    rect = label.get_rect(center=(x, y))
    surface.blit(label, rect)


def draw_grid(surface: pygame.Surface, grid: List[List[Tuple[int, int, int]]]) -> None:
    """Draw the background grid lines."""
    for i in range(ROWS + 1):
        pygame.draw.line(surface, GRID_LINE_COLOR, (0, i * BLOCK_SIZE), (PLAY_WIDTH, i * BLOCK_SIZE))
    for j in range(COLUMNS + 1):
        pygame.draw.line(surface, GRID_LINE_COLOR, (j * BLOCK_SIZE, 0), (j * BLOCK_SIZE, PLAY_HEIGHT))


def draw_window(surface: pygame.Surface, grid: List[List[Tuple[int, int, int]]], score: int = 0, next_piece: Piece = None) -> None:
    """Render the main game window, including grid, score and next piece."""
    surface.fill((0, 0, 0))
    # Draw playing field background
    pygame.draw.rect(surface, BACKGROUND_COLOR, (0, 0, PLAY_WIDTH, PLAY_HEIGHT))
    # Draw locked and current grid blocks
    for i, row in enumerate(grid):
        for j, colour in enumerate(row):
            pygame.draw.rect(surface, colour, (j * BLOCK_SIZE, i * BLOCK_SIZE, BLOCK_SIZE, BLOCK_SIZE))
    # Draw grid lines over the blocks
    draw_grid(surface, grid)
    # Draw side panel (score and next piece)
    panel_x = PLAY_WIDTH + 20
    draw_text_middle(surface, f'Score: {score}', 24, TEXT_COLOR, panel_x + 80, 50)
    if next_piece:
        draw_text_middle(surface, 'Next:', 24, TEXT_COLOR, panel_x + 80, 120)
        for i, line in enumerate(next_piece.shape):
            for j, cell in enumerate(line):
                if cell == '0':
                    pygame.draw.rect(
                        surface,
                        next_piece.colour,
                        (panel_x + j * BLOCK_SIZE // 2, 150 + i * BLOCK_SIZE // 2,
                         BLOCK_SIZE // 2, BLOCK_SIZE // 2)
                    )
    # Border around playing area
    pygame.draw.rect(surface, TEXT_COLOR, (0, 0, PLAY_WIDTH, PLAY_HEIGHT), 2)


def main() -> None:
    """The main game loop."""
    pygame.init()
    win = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption('Green Tetris')
    clock = pygame.time.Clock()
    # Game state
    locked_positions: Dict[Tuple[int, int], Tuple[int, int, int]] = {}
    grid = create_grid(locked_positions)
    current_piece = get_random_piece()
    next_piece = get_random_piece()
    fall_time = 0
    fall_speed = 0.5  # seconds per fall step; will decrease as player scores
    level_speed_increase = 0.005
    score = 0
    running = True
    while running:
        grid = create_grid(locked_positions)
        fall_time += clock.get_rawtime()
        clock.tick(FPS)
        # Move piece down automatically based on fall_speed
        if fall_time / 1000 >= fall_speed:
            fall_time = 0
            current_piece.y += 1
            if not valid_space(current_piece, grid) and current_piece.y > 0:
                current_piece.y -= 1
                # Add piece to locked and spawn new one
                for pos in convert_shape_format(current_piece):
                    locked_positions[(pos[0], pos[1])] = current_piece.colour
                current_piece = next_piece
                next_piece = get_random_piece()
                # Clear completed rows and update score
                cleared = clear_rows(grid, locked_positions)
                if cleared > 0:
                    score += cleared * 100
                    # Increase speed slightly per cleared row
                    fall_speed = max(0.05, fall_speed - level_speed_increase * cleared)
        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                    break
                if event.key == pygame.K_LEFT:
                    current_piece.x -= 1
                    if not valid_space(current_piece, grid):
                        current_piece.x += 1
                elif event.key == pygame.K_RIGHT:
                    current_piece.x += 1
                    if not valid_space(current_piece, grid):
                        current_piece.x -= 1
                elif event.key == pygame.K_DOWN:
                    current_piece.y += 1
                    if not valid_space(current_piece, grid):
                        current_piece.y -= 1
                elif event.key == pygame.K_UP:
                    # Rotate clockwise
                    current_piece.rotation = (current_piece.rotation + 1) % len(SHAPE_ROTATIONS[current_piece.shape_index])
                    if not valid_space(current_piece, grid):
                        current_piece.rotation = (current_piece.rotation - 1) % len(SHAPE_ROTATIONS[current_piece.shape_index])
                elif event.key == pygame.K_SPACE:
                    # Hard drop: move down until collision
                    while valid_space(current_piece, grid):
                        current_piece.y += 1
                    current_piece.y -= 1
        # Draw everything
        draw_window(win, grid, score, next_piece)
        pygame.display.update()
        # Check if we've lost
        if check_lost(locked_positions):
            draw_text_middle(win, 'GAME OVER', 40, TEXT_COLOR, PLAY_WIDTH // 2, PLAY_HEIGHT // 2)
            pygame.display.update()
            pygame.time.delay(2000)
            running = False
    pygame.quit()


if __name__ == '__main__':
    main()