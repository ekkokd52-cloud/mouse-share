import time

from mouseshare.core.events import KeyboardEvent
from mouseshare.core.key_codes import (
    ConsumerKeyCode,
    HIDUsage,
    HIDUsagePage,
)
from mouseshare.input.platforms.macos import MacOSInputInjector

MEDIA_KEYS = {
    "1": ("افزایش صدا", ConsumerKeyCode.VOLUME_INCREMENT),
    "2": ("کاهش صدا", ConsumerKeyCode.VOLUME_DECREMENT),
    "3": ("قطع و وصل صدا", ConsumerKeyCode.MUTE),
    "4": ("پخش / توقف", ConsumerKeyCode.PLAY_PAUSE),
    "5": ("آهنگ بعدی", ConsumerKeyCode.SCAN_NEXT_TRACK),
    "6": ("آهنگ قبلی", ConsumerKeyCode.SCAN_PREVIOUS_TRACK),
}


def send_media_key(injector, key_code):
    key = HIDUsage(
        HIDUsagePage.CONSUMER,
        key_code.value,
    )

    injector.inject(KeyboardEvent(key, True))
    time.sleep(0.1)
    injector.inject(KeyboardEvent(key, False))


def main():
    injector = MacOSInputInjector()

    while True:
        print("\n--- Media Key Test ---")

        for number, (name, _) in MEDIA_KEYS.items():
            print(f"{number}: {name}")

        print("0: خروج")

        choice = input("انتخاب کن: ")

        if choice == "0":
            break

        if choice not in MEDIA_KEYS:
            print("انتخاب نامعتبر است.")
            continue

        name, key_code = MEDIA_KEYS[choice]

        print(f"در حال آزمایش: {name}")
        send_media_key(injector, key_code)


if __name__ == "__main__":
    main()
