"""Graphics. The only package allowed to import pygame.

Nothing is imported here on purpose: `import antkingdom.render` must not pull in
pygame, so headless machines can still import the package tree.
Use `from antkingdom.render.viewer import Viewer`.
"""
