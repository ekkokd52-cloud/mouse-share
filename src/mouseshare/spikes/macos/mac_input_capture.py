import CoreFoundation
import Quartz


class MacInputCapture:
    def __init__(self):
        self.event_tap = None
        self.run_loop_source = None
        self.run_loop = None

    def event_callback(self, proxy, event_type, event, user_info):
        if event_type == Quartz.kCGEventMouseMoved:
            x, y = Quartz.CGEventGetLocation(event)
            print(f"Mouse position: x={x}, y={y}")

        elif event_type == Quartz.kCGEventLeftMouseDown:
            print("Left mouse button pressed.")

        elif event_type == Quartz.kCGEventLeftMouseUp:
            print("Left mouse button released.")

        elif event_type == Quartz.kCGEventRightMouseDown:
            print("Right mouse button pressed.")

        elif event_type == Quartz.kCGEventRightMouseUp:
            print("Right mouse button released.")

        elif event_type == Quartz.kCGEventScrollWheel:
            print("scroll detected.")

            """vertical scroll"""
            delta_axis1 = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGScrollWheelEventDeltaAxis1
            )
            print(f"delta vertical scroll called: {delta_axis1} identified.")

            point_delta_axis1 = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGScrollWheelEventPointDeltaAxis1
            )
            print(f"point vertical scroll called: {point_delta_axis1} identified.")

            fixed_delta_axis1 = Quartz.CGEventGetDoubleValueField(
                event, Quartz.kCGScrollWheelEventFixedPtDeltaAxis1
            )
            print(f"fixed vertical scroll called: {fixed_delta_axis1} identified.")

            """horizontal scroll"""
            delta_axis2 = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGScrollWheelEventDeltaAxis2
            )
            print(f"delta horizontal scroll called: {delta_axis2} identified.")

            point_delta_axis2 = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGScrollWheelEventPointDeltaAxis2
            )
            print(f"point horizontal scroll called: {point_delta_axis2} identified.")

            fixed_delta_axis2 = Quartz.CGEventGetDoubleValueField(
                event, Quartz.kCGScrollWheelEventFixedPtDeltaAxis2
            )
            print(f"fixed horizontal scroll called: {fixed_delta_axis2} identified.")

            # vertical_scroll = Quartz.CGEventGetIntegerValueField(
            #     event, Quartz.kCGScrollWheelEventPointDeltaAxis1
            # )
            # print(f"Vertival scroll: {vertical_scroll}")

            # horizontal_scroll = Quartz.CGEventGetIntegerValueField(
            #     event, Quartz.kCGScrollWheelEventPointDeltaAxis2
            # )
            # print(f"horizontal scroll: {horizontal_scroll}")

        elif event_type == Quartz.kCGEventKeyDown:
            print("A key just pressed.")
            key_code = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGKeyboardEventKeycode
            )
            print(f"Key {key_code} was pressed.")

        elif event_type == Quartz.kCGEventKeyUp:
            print("A key just released.")
            key_code = Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGKeyboardEventKeycode
            )
            print(f"Key {key_code} was released.")

        elif event_type == Quartz.kCGEventLeftMouseDragged or event_type == Quartz.kCGEventRightMouseDragged or event_type == Quartz.kCGEventOtherMouseDragged:
            x, y = Quartz.CGEventGetLocation(event)
            print(f"Mouse position: x={x}, y={y}")

        return event

    def start(self):
        event_mask = Quartz.CGEventMaskBit(Quartz.kCGEventMouseMoved)
        event_mask1 = Quartz.CGEventMaskBit(Quartz.kCGEventLeftMouseDown)
        event_mask2 = Quartz.CGEventMaskBit(Quartz.kCGEventLeftMouseUp)
        event_mask3 = Quartz.CGEventMaskBit(Quartz.kCGEventRightMouseDown)
        event_mask4 = Quartz.CGEventMaskBit(Quartz.kCGEventRightMouseUp)
        event_mask5 = Quartz.CGEventMaskBit(Quartz.kCGEventScrollWheel)
        event_mask6 = Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown)
        event_mask7 = Quartz.CGEventMaskBit(Quartz.kCGEventKeyUp)
        event_mask8 = Quartz.CGEventMaskBit(Quartz.kCGEventLeftMouseDragged)
        event_mask9 = Quartz.CGEventMaskBit(Quartz.kCGEventRightMouseDragged)
        event_mask10 = Quartz.CGEventMaskBit(Quartz.kCGEventOtherMouseDragged)
        event_mask = (
            event_mask
            | event_mask1
            | event_mask2
            | event_mask3
            | event_mask4
            | event_mask5
            | event_mask6
            | event_mask7
            | event_mask8
            | event_mask9
            | event_mask10
        )

        self.event_tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGTailAppendEventTap,
            Quartz.kCGEventTapOptionListenOnly,
            event_mask,
            self.event_callback,
            None,
        )

        if self.event_tap is None:
            raise RuntimeError("Could not create Event Tap.")

        self.run_loop_source = CoreFoundation.CFMachPortCreateRunLoopSource(
            None, self.event_tap, 0
        )

        if self.run_loop_source is None:
            raise RuntimeError("Could not create Run Loop Source.")

        self.run_loop = CoreFoundation.CFRunLoopGetCurrent()

        CoreFoundation.CFRunLoopAddSource(
            self.run_loop,
            self.run_loop_source,
            CoreFoundation.kCFRunLoopCommonModes,
        )

        Quartz.CGEventTapEnable(self.event_tap, True)

        CoreFoundation.CFRunLoopRun()

    def stop(self):
        if self.event_tap is not None:
            Quartz.CGEventTapEnable(self.event_tap, False)

        if self.run_loop is not None and self.run_loop_source is not None:
                CoreFoundation.CFRunLoopRemoveSource(
                    self.run_loop,
                    self.run_loop_source,
                    CoreFoundation.kCFRunLoopCommonModes,
                )

        if self.event_tap is not None:
            Quartz.CFMachPortInvalidate(self.event_tap)

        if self.run_loop is not None:
            CoreFoundation.CFRunLoopStop(self.run_loop)


def main():
    capture = MacInputCapture()

    try:
        capture.start()
    except KeyboardInterrupt:
        capture.stop()
        print("Input capture stopped.")


if __name__ == "__main__":
    main()