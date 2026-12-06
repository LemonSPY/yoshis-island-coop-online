import unittest
from controls import DEFAULTS, key_name, validate, ini_text

class ControlsTests(unittest.TestCase):
    def test_custom_bindings_are_serialized_for_local_seat(self):
        keys = dict(DEFAULTS, b='J', y='K', a='U')
        text = ini_text(keys)
        self.assertTrue(text.startswith('[player1]\n'))
        self.assertIn('b=J\n', text)
        self.assertIn('y=K\n', text)
        self.assertNotIn('[player2]', text)

    def test_duplicate_or_invalid_bindings_rejected(self):
        for keys in [dict(DEFAULTS, b='W'), dict(DEFAULTS, b='bad\ny=oops'), {}]:
            with self.assertRaises(ValueError): validate(keys)

    def test_capture_names(self):
        for key, name in [('j', 'J'), ('Control_R', 'Right Ctrl'), ('Shift_L', 'Left Shift'), ('Up', 'Up'), ('KP_2', 'Keypad 2')]:
            self.assertEqual(key_name(key), name)
        self.assertIsNone(key_name('Escape'))

if __name__ == '__main__': unittest.main()
