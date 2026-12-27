"""Tests for title screen level selection and shortcut handling."""

import asyncio
import os
import unittest
from unittest.mock import patch


os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from chambercourt.chambercourt_game import ChambercourtGame  # noqa: E402


def keydown(key: int, mod: int = 0) -> pygame.event.Event:
    """Create a synthetic `KEYDOWN` event."""
    return pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod)


class TitleScreenKeyTests(unittest.TestCase):
    """Verify title screen key handling preserves the selected level."""

    def setUp(self) -> None:
        """Create a minimal game instance with 20 levels."""
        self.game = ChambercourtGame()
        self.game.num_levels = 20
        self.game.version = "0.0.0"
        self.game.surface = pygame.Surface((320, 256))
        self.game.screen_size = (320, 256)
        self.game.screen_scale = 1
        self.game.font_pixels = 8

    def test_unrelated_and_modifier_keys_keep_level(self) -> None:
        """Pressing M, F, letters, or bare modifiers must not reset level."""
        for key in (
            pygame.K_m,
            pygame.K_f,
            pygame.K_a,
            pygame.K_LALT,
            pygame.K_LSUPER,
            pygame.K_LCTRL,
            pygame.K_LSHIFT,
        ):
            with self.subTest(key=key):
                level, change, play = self.game._handle_title_keydown(
                    keydown(key), 7
                )
                self.assertEqual((level, change, play), (7, 0, False))
                self.assertFalse(self.game.exit)

    def test_wm_shortcut_chords_are_ignored(self) -> None:
        """Chords with Ctrl, Alt, or GUI modifiers must be ignored."""
        chords = (
            (pygame.K_2, pygame.KMOD_GUI),
            (pygame.K_LEFT, pygame.KMOD_ALT),
            (pygame.K_q, pygame.KMOD_CTRL),
            (pygame.K_SPACE, pygame.KMOD_CTRL),
            (pygame.K_BACKSPACE, pygame.KMOD_ALT),
            (pygame.K_DELETE, pygame.KMOD_GUI),
        )
        for key, mod in chords:
            with self.subTest(key=key, mod=mod):
                level, change, play = self.game._handle_title_keydown(
                    keydown(key, mod), 12
                )
                self.assertEqual((level, change, play), (12, 0, False))
                self.assertFalse(self.game.exit)
                self.assertFalse(self.game.quit)

    def test_global_inputs_ignore_shortcut_chords(self) -> None:
        """Plain M and Shift+M toggle music; modified M chords are ignored."""
        with (
            patch.object(self.game, "set_music_volume") as set_volume,
            patch("pygame.mouse.set_visible"),
        ):
            self.game.handle_global_inputs(keydown(pygame.K_m))
            self.assertTrue(self.game.music_muted)
            self.game.handle_global_inputs(keydown(pygame.K_m, pygame.KMOD_SHIFT))
            self.assertFalse(self.game.music_muted)
            self.assertEqual(set_volume.call_count, 2)

            for mod in (pygame.KMOD_GUI, pygame.KMOD_CTRL, pygame.KMOD_ALT):
                self.game.handle_global_inputs(keydown(pygame.K_m, mod))
                self.assertFalse(self.game.music_muted)
            self.assertEqual(set_volume.call_count, 2)

    def test_digit_entry_and_editing(self) -> None:
        """Digits build and clamp levels; Shift/NumLock work; editing clears."""
        level: int | None = None
        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_0), level)
        self.assertIsNone(level)

        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_1), level)
        level, _, _ = self.game._handle_title_keydown(
            keydown(pygame.K_2, pygame.KMOD_SHIFT), level
        )
        self.assertEqual(level, 12)

        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_BACKSPACE), level)
        self.assertEqual(level, 1)
        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_BACKSPACE), level)
        self.assertIsNone(level)
        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_BACKSPACE), level)
        self.assertIsNone(level)

        level, _, _ = self.game._handle_title_keydown(
            keydown(pygame.K_KP_3, pygame.KMOD_NUM), level
        )
        self.assertEqual(level, 3)
        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_9), level)
        self.assertEqual(level, 20)

        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_DELETE), level)
        self.assertIsNone(level)
        level, _, _ = self.game._handle_title_keydown(keydown(pygame.K_4), level)
        self.assertEqual(level, 4)

    def test_title_screen_flow_preserves_level_and_mutes_music(self) -> None:
        """End-to-end title screen preserves level across M and WM shortcuts."""
        async def noop_clock() -> None:
            return None

        event_batches = [
            [
                keydown(pygame.K_RIGHT),
                keydown(pygame.K_m),
                keydown(pygame.K_LSUPER),
                keydown(pygame.K_1, pygame.KMOD_GUI),
                keydown(pygame.K_SPACE),
            ]
        ]

        with (
            patch.object(self.game, "load_music"),
            patch.object(self.game, "set_music_volume"),
            patch.object(self.game, "handle_quit_event"),
            patch.object(self.game, "reinit_screen"),
            patch.object(self.game, "print_screen", return_value=(0, 0)),
            patch.object(self.game, "print_screen_raw", return_value=(0, 0)),
            patch.object(self.game, "text_width", return_value=8),
            patch.object(
                self.game, "scale_surface", return_value=pygame.Surface((8, 8))
            ),
            patch.object(self.game, "clock_tick", side_effect=noop_clock),
            patch("chambercourt.game.clear_keys"),
            patch("pygame.display.flip"),
            patch("pygame.event.get", side_effect=event_batches),
            patch("pygame.mouse.set_visible"),
        ):
            selected = asyncio.run(
                self.game.title_screen(pygame.Surface((8, 8)), "Instructions\n\n\n")
            )

        self.assertEqual(selected, 2)
        self.assertTrue(self.game.music_muted)


if __name__ == "__main__":
    unittest.main()
