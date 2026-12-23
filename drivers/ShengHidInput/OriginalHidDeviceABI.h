// The Muyu tree carries the IOHIDFamily source pinned by the OS profile.
// NativeHidInput was written against the generated original-device ABI; the
// pinned public header defines the same 207-slot IOHIDDevice class, so use it
// directly instead of duplicating generated declarations.
#pragma once
#include <IOKit/hid/IOHIDDevice.h>
