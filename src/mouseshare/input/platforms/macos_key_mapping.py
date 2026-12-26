from ...core.key_codes import ConsumerKeyCode, HIDUsage, HIDUsagePage, KeyboardKeyCode

MACOS_KEY_MAPPING = {
    # The letters:
    0: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_A.value),
    1: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_S.value),
    2: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_D.value),
    3: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F.value),
    4: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_H.value),
    5: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_G.value),
    6: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_Z.value),
    7: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_X.value),
    8: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_C.value),
    9: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_V.value),
    11: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_B.value),
    12: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_Q.value),
    13: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_W.value),
    14: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_E.value),
    15: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_R.value),
    16: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_Y.value),
    17: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_T.value),
    31: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_O.value),
    32: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_U.value),
    34: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_I.value),
    35: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_P.value),
    37: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_L.value),
    38: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_J.value),
    40: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_K.value),
    45: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_N.value),
    46: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_M.value),

    # The numbers above the keyboard:
    18: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_1.value),
    19: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_2.value),
    20: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_3.value),
    21: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_4.value),
    23: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_5.value),
    22: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_6.value),
    26: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_7.value),
    28: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_8.value),
    25: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_9.value),
    29: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_0.value),

    # The Signs and Punctuation:
    24: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_EQUAL.value),
    27: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_MINUS.value),
    30: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_RIGHT_BRACKET.value),
    33: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_LEFT_BRACKET.value),
    39: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_APOSTROPHE.value),
    41: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_SEMICOLON.value),
    42: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_BACKSLASH.value),
    43: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_COMMA.value),
    44: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_SLASH.value),
    47: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_PERIOD.value),
    50: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_GRAVE.value),

    # Control Keys:
    36: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_ENTER.value),
    48: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_TAB.value),
    49: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_SPACE.value),
    51: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_BACKSPACE.value),
    53: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_ESCAPE.value),
    117: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_DELETE_FORWARD.value),
    57: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_CAPS_LOCK.value),
    114: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_HELP.value),

    # Navigation keys:
    123: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_LEFT_ARROW.value),
    124: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_RIGHT_ARROW.value),
    125: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_DOWN_ARROW.value),
    126: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_UP_ARROW.value),
    115: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_HOME.value),
    119: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_END.value),
    116: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_PAGE_UP.value),
    121: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_PAGE_DOWN.value),

    # Function keys:
    122: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F1.value),
    120: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F2.value),
    99: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F3.value),
    118: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F4.value),
    96: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F5.value),
    97: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F6.value),
    98: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F7.value),
    100: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F8.value),
    101: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F9.value),
    109: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F10.value),
    103: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F11.value),
    111: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F12.value),
    105: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F13.value),
    107: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F14.value),
    113: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F15.value),
    106: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F16.value),
    64: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F17.value),
    79: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F18.value),
    80: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F19.value),
    90: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_F20.value),

    # Modifier keys:
    55: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.LEFT_GUI.value),
    54: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.RIGHT_GUI.value),
    56: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.LEFT_SHIFT.value),
    60: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.RIGHT_SHIFT.value),
    58: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.LEFT_ALT.value),
    61: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.RIGHT_ALT.value),
    59: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.LEFT_CONTROL.value),
    62: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.RIGHT_CONTROL.value),

    # Numeric Keypad:
    82: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_0.value),
    83: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_1.value),
    84: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_2.value),
    85: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_3.value),
    86: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_4.value),
    87: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_5.value),
    88: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_6.value),
    89: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_7.value),
    91: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_8.value),
    92: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_9.value),
    65: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_DECIMAL.value),
    67: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_MULTIPLY.value),
    69: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_ADD.value),
    75: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_DIVIDE.value),
    76: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_ENTER.value),
    78: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_SUBTRACT.value),
    81: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_EQUAL.value),
    71: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_CLEAR.value),

    # JIS keys:
    93: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_INTERNATIONAL_3.value),
    94: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_INTERNATIONAL_1.value),
    95: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEYPAD_COMMA.value),
    102: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_LANG_2.value),
    104: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_LANG_1.value),

    # ISO keys:
    10: HIDUsage(HIDUsagePage.KEYBOARD_KEYPAD, KeyboardKeyCode.KEY_NON_US_HASH.value),
}


MACOS_CONSUMER_MAPPING = {
     0: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.VOLUME_INCREMENT.value),
     1: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.VOLUME_DECREMENT.value),
     2: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.BRIGHTNESS_INCREMENT.value),
     3: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.BRIGHTNESS_DECREMENT.value),
     7: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.MUTE.value),
     16: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.PLAY_PAUSE.value),
     17: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.SCAN_NEXT_TRACK.value),
     18: HIDUsage(HIDUsagePage.CONSUMER, ConsumerKeyCode.SCAN_PREVIOUS_TRACK.value),
}


HID_TO_MACOS_MAPPING = {}

for key, value in MACOS_KEY_MAPPING.items():
    HID_TO_MACOS_MAPPING[value] = key


HID_TO_MACOS_CONSUMER_MAPPING = {}

for key, value in MACOS_CONSUMER_MAPPING.items():
    HID_TO_MACOS_CONSUMER_MAPPING[value] = key