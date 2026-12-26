import ctypes

iokit = ctypes.CDLL(
    "/System/Library/Frameworks/IOKit.framework/IOKit"
)

corefoundation = ctypes.CDLL(
    "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
)

c_void_p = ctypes.c_void_p
c_int32 = ctypes.c_int32
c_uint32 = ctypes.c_uint32
c_long = ctypes.c_long


iokit.IOHIDManagerCreate.restype = c_void_p
iokit.IOHIDManagerCreate.argtypes = [c_void_p, ctypes.c_int]


iokit.IOHIDManagerSetDeviceMatching.restype = None
iokit.IOHIDManagerSetDeviceMatching.argtypes = [c_void_p, c_void_p]

IOHIDValueCallback = ctypes.CFUNCTYPE(
    None, c_void_p, c_int32, c_void_p, c_void_p
)

iokit.IOHIDManagerRegisterInputValueCallback.restype = None
iokit.IOHIDManagerRegisterInputValueCallback.argtypes = [
    c_void_p,
    IOHIDValueCallback,
    c_void_p,
]

iokit.IOHIDManagerScheduleWithRunLoop.restype = None
iokit.IOHIDManagerScheduleWithRunLoop.argtypes = [
    c_void_p, c_void_p, c_void_p
]

iokit.IOHIDManagerOpen.restype = c_int32
iokit.IOHIDManagerOpen.argtypes = [c_void_p, ctypes.c_int]

iokit.IOHIDValueGetElement.restype = c_void_p
iokit.IOHIDValueGetElement.argtypes = [c_void_p]

iokit.IOHIDElementGetUsagePage.restype = c_uint32
iokit.IOHIDElementGetUsagePage.argtypes = [c_void_p]

iokit.IOHIDElementGetUsage.restype = c_uint32
iokit.IOHIDElementGetUsage.argtypes = [c_void_p]

iokit.IOHIDValueGetIntegerValue.restype = c_long
iokit.IOHIDValueGetIntegerValue.argtypes = [c_void_p]

corefoundation.CFRunLoopGetCurrent.restype = c_void_p
corefoundation.CFRunLoopGetCurrent.argtypes = []

corefoundation.CFRunLoopRunInMode.restype = c_int32
corefoundation.CFRunLoopRunInMode.argtypes = [
    c_void_p, ctypes.c_double, ctypes.c_ubyte
]

default_mode = c_void_p.in_dll(
    corefoundation, "kCFRunLoopDefaultMode"
).value


def handle_hid_input(context, result, sender, value):
    try:
        if not value:
            return

        element = iokit.IOHIDValueGetElement(value)

        if not element:
            return

        usage_page = iokit.IOHIDElementGetUsagePage(element)
        usage = iokit.IOHIDElementGetUsage(element)
        value_data = iokit.IOHIDValueGetIntegerValue(value)

        print(
            f"Usage Page: {usage_page:#06x} | "
            f"Usage: {usage:#06x} | "
            f"Value: {value_data}"
        )

    except Exception as error: # noqa: BLE001
        print("Callback error:", error)


hid_callback = IOHIDValueCallback(handle_hid_input)


manager = iokit.IOHIDManagerCreate(None, 0)

if not manager:
    raise RuntimeError("Could not create HID Manager")


try:
    iokit.IOHIDManagerSetDeviceMatching(manager, None)

    iokit.IOHIDManagerRegisterInputValueCallback(
        manager, hid_callback, None
    )

    run_loop = corefoundation.CFRunLoopGetCurrent()

    if not run_loop:
        raise RuntimeError("Could not get current Run Loop")

    iokit.IOHIDManagerScheduleWithRunLoop(
        manager, run_loop, default_mode
    )

    result = iokit.IOHIDManagerOpen(manager, 0)

    if result != 0:
        raise RuntimeError(f"IOHIDManagerOpen failed: {result}")

    print("HID monitoring started.")
    print("Press media keys. Press Ctrl+C to stop.")

    while True:
        corefoundation.CFRunLoopRunInMode(
            default_mode, 1.0, True
        )

except KeyboardInterrupt:
    print("\nHID monitoring stopped.")

finally:
    iokit.IOHIDManagerClose(manager, 0)
    corefoundation.CFRelease(manager)