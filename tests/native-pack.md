# Sonic 3 & Knuckles data integration

On feature/sonic3k-native, use the existing transfer page and select the intended storage.
Upload your own Sonic3ku.rsdk under Retro game packs -> Sonic 3 & Knuckles.
The server stores it as retro/sonic3k-origins.rsdk under the current app data root
(local or selected network storage) or SonicWebMania/retro on a USB drive.
The Mania upload rejects the identified Sonic 3 pack, including renamed copies.
The Windows executable is not required or packaged.

The native reader checks archive bounds, the initial stage and scene keys and the
decoded GameConfig scene list. Duplicate required entries and out-of-bounds
table entries are rejected. It does not validate all assets. The C parser is
from the feature/sonic3k-origins preview at 4ff5f5b. The application stores no
decoded assets. To run host tests with synthetic metadata or with your own pack:

    python3 tests/native-pack.py
    python3 tests/native-pack.py /path/to/Sonic3ku.rsdk

On the TV, start an existing playable game. Under Back -> Games, check the
Sonic 3 & Knuckles row before upload, after upload, and after removal.
The row should report each state without switching games or changing Mania saves.
Only the data path is integrated. No compatible gameplay module is linked yet.
With only this pack installed, the app stays on the setup screen. The existing
Origins sound/video converters do not produce Sonic 3 content.
