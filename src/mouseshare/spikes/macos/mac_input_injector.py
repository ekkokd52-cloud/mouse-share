import Quartz


class MacInputInjector:
    def move_mouse(self,dx,dy):
        event = Quartz.CGEventCreate(None)
        x,y = Quartz.CGEventGetLocation(event)

        new_x = x + dx
        new_y = y + dy
        print(f"Current position: {x},{y}")
        print(f"Mouse moved: {new_x},{new_y}")

        mouse_event = Quartz.CGEventCreateMouseEvent(
            None,
            Quartz.kCGEventMouseMoved,
            (new_x, new_y),
            Quartz.kCGMouseButtonLeft
        )

        Quartz.CGEventPost(
            Quartz.kCGHIDEventTap,
             mouse_event
        )

    def click_mouse(self,button):
        event = Quartz.CGEventCreate(None)
        x,y = Quartz.CGEventGetLocation(event)

        if button == "left":
            print("Left button click event.")
            mouse_down_left_event = Quartz.CGEventCreateMouseEvent(
                None,
                Quartz.kCGEventLeftMouseDown,
                (x,y),
                Quartz.kCGMouseButtonLeft
            )
            Quartz.CGEventPost(
                Quartz.kCGHIDEventTap,
                mouse_down_left_event
            )
            mouse_up_left_event = Quartz.CGEventCreateMouseEvent(
                None,
                Quartz.kCGEventLeftMouseUp,
                (x,y),
                Quartz.kCGMouseButtonLeft
            )
            Quartz.CGEventPost(
                Quartz.kCGHIDEventTap,
                mouse_up_left_event
            )

        elif button == "right":
            print("Right button click event.")
            mouse_down_right_event = Quartz.CGEventCreateMouseEvent(
                None,
                Quartz.kCGEventRightMouseDown,
                (x,y),
                Quartz.kCGMouseButtonRight
            )
            Quartz.CGEventPost(
                Quartz.kCGHIDEventTap,
                mouse_down_right_event
            )
            mouse_up_right_event = Quartz.CGEventCreateMouseEvent(
                None,
                Quartz.kCGEventRightMouseUp,
                (x,y),
                Quartz.kCGMouseButtonRight
            )
            Quartz.CGEventPost(
                Quartz.kCGHIDEventTap,
                mouse_up_right_event
            )
        else:
            raise ValueError("Invalid mouse button")
    

    def press_key(self,key):
        keyboard_down_event = Quartz.CGEventCreateKeyboardEvent(
            None,
            key,
            True
        )
        Quartz.CGEventPost(
            Quartz.kCGHIDEventTap,
            keyboard_down_event
        )

    def release_key(self,key):
        keyboard_up_event = Quartz.CGEventCreateKeyboardEvent(
            None,
            key,
            False
        )
        Quartz.CGEventPost(
            Quartz.kCGHIDEventTap,
            keyboard_up_event
        )

    def scroll(self,dx,dy):
        scroll_event = Quartz.CGEventCreateScrollWheelEvent(
            None,
            Quartz.kCGScrollEventUnitPixel,
            2,
            dy,
            dx
        )
        Quartz.CGEventPost(
            Quartz.kCGHIDEventTap,
            scroll_event
        )


def main():
    inject = MacInputInjector()
    inject.move_mouse(200,0)
    inject.click_mouse("left")
    inject.click_mouse("right")
    inject.press_key(0)
    inject.release_key(0)
    inject.scroll(-100,0)
    inject.scroll(-5000,0)

if __name__ == "__main__":
    main()