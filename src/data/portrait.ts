/**
 * The portrait's grid.
 *
 * The picture is 189 cells across and 119 down, and a cell is one and a half
 * times taller than it is wide.
 *
 * The grid is committed to the repository. The picture it draws is in
 * `static/portrait.png`.
 */

/** Cells across. */
export const PORTRAIT_COLS = 189;

/** Cells down. */
export const PORTRAIT_ROWS = 119;

/** How much taller a cell is than it is wide. */
export const PORTRAIT_CELL_RATIO = 1.6;

/** The brightest cell of the picture. */
export const PORTRAIT_LIGHT_MIN = 80;

/** The darkest cell of the picture. */
export const PORTRAIT_LIGHT_MAX = 252;

/** The picture. */
export const PORTRAIT_PICTURE = '/portrait.png';

/** The height map below it. */
export const PORTRAIT_HEIGHT = '/portrait-height.png';
