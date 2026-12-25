# ReplayFPS for Minecraft 1.21.1

A Fabric client-side ReplayMod addon that records high-frequency client camera/player data and uses it during replay playback for smoother first-person footage.

## Target
- Minecraft 1.21.1
- Fabric Loader / Java 21
- ReplayMod 1.21.x
- ReplayMod Audio Renderer is a separate optional ReplayMod addon. ReplayFPS does not record or package audio.

## Build
Run `gradle build` with Java 21. The remapped mod JAR is produced in `build/libs`.

The optional `ccap_viewer` desktop viewer is intentionally excluded from this project build; no CraftFX dependency is needed.

## Upstream
Based on Igrium's ReplayFPS project. Original project documentation and binary format specification are retained in this repository.
