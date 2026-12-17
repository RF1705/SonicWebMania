# Native v5U configuration reader

The C11 interface in config.h consumes decoded memory buffers. It has no
dependency on Python, the Windows binary, the game engine or heap allocation.
Keep the backing buffers alive while using name views. The caller supplies
scene and group arrays and must discard outputs if a function returns zero.

The parser reads the game configuration through the scene list, the stage
configuration through the local class list, and each scene's serialized
object groups. It skips compressed layers without inflating or validating
their contents. Empty groups can occur alongside groups with placed objects.
Preserve repeated class slots and prepend global classes only if requested.

## Local compatibility check

From the repository root, with Python 3 and a host C compiler on Linux or macOS:

    python3 tools/sonic3k/test_native_config.py
    python3 tools/sonic3k/audit_config.py /path/to/Sonic3ku.rsdk /path/to/SonicOrigins.exe

The audit compiles a temporary native reader, uses the existing pack reader
and statically inspects registration names for the supported Windows build.
It never launches the supplied executable. Keep the inputs and any generated
reports outside the repository. CI uses synthetic buffers only.

Use --json for per-folder details. The audit counts scene entries, including
repeated references, and skips folders without a stage configuration. For
unmatched names, zero means a group with no placed instances. An absent key
means no matching group and a null scene means the scene file was missing.
Use --strict to return a nonzero status on missing configurations, missing
scenes or unknown registration names. A name match does not establish that
a class has native callbacks or that a scene is playable. This reader is
not wired into the production selector or the webOS build.
