# Changelog

## Unreleased

### Fixed

- Player settings (name, team, avatar, health and so on) are now locked while a match is running:
  changing them mid-match caused problems.

### Added

- Background music from your own audio files in `data/music/`: it plays during the match, pauses with
  it and gets quieter while the announcer speaks. Muted by default on the TV page.

### Changed

- The guide and the on-screen messages explain how to switch a blaster on in Bluetooth mode (hold
  the trigger while pressing power). The messages will be in the next build.

## 0.1.1 - 2026-12-28

### Fixed

- Player avatars were missing from the Windows build and from the source ZIP ("Avatars not found
  (avatars.zip missing)"). The file is now part of the repository.

### Changed

- The automated build now fails if an avatar cannot be loaded.

## 0.1.0 - 2026-12-27

First public release.

### Added

- Matches free for all or in teams, against the clock or to a target score.
- Per-player health, lives, damage, respawn and magazine settings.
- Live screen, player close-ups and victory screen with statistics and badges.
- AI-voiced announcer and 5 languages (English, French, Spanish, German, Italian).
- TV and phone display on the local network, and a demo mode without blasters.
- Windows build.
