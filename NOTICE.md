# Pocket Tools for SHARP Pocket Computer

## Français

La conversion cassette utilise **Pocket Tools 2.09 c2d du 6 janvier 2021**. Le transfert série et la lecture ou l’enregistrement d’un WAV brut fonctionnent indépendamment de ces outils.

Sous macOS et Linux, Pocket Link vérifie les sources puis les compile localement. Sous Windows, si les outils sont absents, choisir lors de la première conversion l’archive ZIP d’origine contenant le dossier `POCKTOOL`. Pocket Link vérifie les empreintes SHA-256 des trois fichiers ci-dessous avant de les installer dans `tools/PocketTools`. Le logiciel vérifie également chaque exécutable avant utilisation. Le manuel de l’archive décrit les formats cassette et les commandes par modèle.

## English

Tape conversion uses **Pocket Tools 2.09 c2d dated 6 January 2021**. Serial transfers and raw WAV playback and recording work independently of these tools.

On macOS and Linux, Pocket Link checks the sources and compiles them locally. On Windows, if prompted on first conversion, select the original ZIP containing the `POCKTOOL` directory. Pocket Link checks the SHA-256 digests of the three files below before installing them in `tools/PocketTools`. It also checks each executable before use. The manual in the archive describes tape formats and commands for each model.

| Outil · Tool | Version | Fonction · Purpose |
|---|---|---|
| bas2img.exe | 6.0.9 c2d(1) | BASIC → image |
| bin2wav.exe | 2.0.9 c2d | Image / BIN → WAV |
| wav2bin.exe | 2.0.9 c2d(1) | WAV → image / BIN, image → BASIC |

## Crédits · Credits

Pocket (Jean-François Laroche), Joachim Bohs, Norbert Roll, Marcus von Cube, Manfred Nosswitz, Olivier De Smet, Torsten Mücker. See the original Pocket Tools manual, sections 15.4 and 15.5, and the original source files for contributions and notices.

Les [sources d’origine](tools/PocketTools/Sources) et les exécutables Windows de Pocket Tools sont distribués sans modification, avec les mentions des auteurs. Les conditions figurent dans chaque fichier C avant la fonction `PrintVersion` et dans la sortie `--version`. La licence MIT de Pocket Link ne couvre pas ces outils. Seule l’archive Python de la release contient les exécutables Windows.

The [original sources](tools/PocketTools/Sources) and Windows executables of Pocket Tools are distributed unmodified with attribution. See each C file before `PrintVersion` and the `--version` output for the original terms. Pocket Link’s MIT license excludes these tools. Only the Python release ZIP includes the Windows executables.

[sounddevice](https://github.com/spatialaudio/python-sounddevice) · [PortAudio](https://www.portaudio.com/) · [pySerial 3.5](licenses/pyserial-3.5-LICENSE.txt)
