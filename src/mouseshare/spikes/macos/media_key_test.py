import ctypes

import CoreFoundation

iokit = ctypes.CDLL(
    "/System/Library/Frameworks/IOKit.framework/IOKit"
)


iokit.IOHIDManagerCreate.restype = ctypes.c_void_p
iokit.IOHIDManagerCreate.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int
]

hid_manager = iokit.IOHIDManagerCreate(None, 0)

if not hid_manager:
    raise RuntimeError("Could not create HID Manager.")

print("HID Manager created.")


iokit.IOHIDManagerSetDeviceMatching.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p
]
iokit.IOHIDManagerSetDeviceMatching.restype = None

iokit.IOHIDManagerSetDeviceMatching(
    hid_manager,
    None
)


IOHIDValueCallback = ctypes.CFUNCTYPE(
    None,
    ctypes.c_void_p,
    ctypes.c_int32,
    ctypes.c_void_p,
    ctypes.c_void_p
)


iokit.IOHIDValueGetElement.argtypes = [
    ctypes.c_void_p
]
iokit.IOHIDValueGetElement.restype = ctypes.c_void_p

iokit.IOHIDValueGetIntegerValue.argtypes = [
    ctypes.c_void_p
]
iokit.IOHIDValueGetIntegerValue.restype = ctypes.c_int64

iokit.IOHIDElementGetUsagePage.argtypes = [
    ctypes.c_void_p
]
iokit.IOHIDElementGetUsagePage.restype = ctypes.c_uint32

iokit.IOHIDElementGetUsage.argtypes = [
    ctypes.c_void_p
]
iokit.IOHIDElementGetUsage.restype = ctypes.c_uint32


def handle_hid_input(context, result, sender, value):

    if result != 0 or not value:
        return

    element = iokit.IOHIDValueGetElement(value)

    if not element:
        return

    usage_page = iokit.IOHIDElementGetUsagePage(element)
    usage = iokit.IOHIDElementGetUsage(element)
    pressed_value = iokit.IOHIDValueGetIntegerValue(value)

    print(
        f"Usage Page: {usage_page:#06x} | "
        f"Usage: {usage:#06x} | "
        f"Value: {pressed_value}"
    )


hid_input_callback = IOHIDValueCallback(handle_hid_input)


iokit.IOHIDManagerRegisterInputValueCallback.argtypes = [
    ctypes.c_void_p,
    IOHIDValueCallback,
    ctypes.c_void_p
]
iokit.IOHIDManagerRegisterInputValueCallback.restype = None

iokit.IOHIDManagerRegisterInputValueCallback(
    hid_manager,
    hid_input_callback,
    None
)


run_loop = CoreFoundation.CFRunLoopGetCurrent()

run_loop_ptr = run_loop.__c_void_p__()
run_loop_mode_ptr = CoreFoundation.kCFRunLoopDefaultMode.__c_void_p__()


iokit.IOHIDManagerScheduleWithRunLoop.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_void_p
]
iokit.IOHIDManagerScheduleWithRunLoop.restype = None

iokit.IOHIDManagerScheduleWithRunLoop(
    hid_manager,
    run_loop_ptr,
    run_loop_mode_ptr
)


iokit.IOHIDManagerOpen.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int
]
iokit.IOHIDManagerOpen.restype = ctypes.c_int32

open_result = iokit.IOHIDManagerOpen(hid_manager, 0)

if open_result != 0:
    raise RuntimeError(
        f"Could not open HID Manager. Error: {open_result}"
    )

print("HID Manager opened.")
print("Listening for keyboard and media key events...")


CoreFoundation.CFRunLoopRun()