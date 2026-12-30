# Changelog

## 0.2.0 - 2026-12-30

The new features of this version have been tested with the simulator only, not yet with real blasters.

### Fixed

- The screen could stay on 0:00 for up to two minutes at the end of a match, with no explanation.
- Starting a match with a missing blaster took up to two minutes; it is now much quicker.
- A blaster that lost the link again just as it came back was never reconnected.
- Pressing Stop after a match no longer starts the closing sequence again (the button is now greyed
  out when no match is running).
- Player settings (name, team, avatar, health and so on) are now locked while a match is running:
  changing them mid-match caused problems.

### Added

- A rankings page: matches, wins, eliminations, deaths and accuracy of every named player, for all
  sessions or for this session. Names are remembered and suggested in the Players tab.
- A small "out of range" notice and a voice call during the match when a blaster loses the link.
- Time can be added or removed while a match is running (-1 min, +30 s, +1 min). Bonus time and pauses
  together are limited to about 10 minutes per match.
- A player can be removed during a match (Players tab): their blaster is stopped and they are left off
  the victory screen. They are back for the next match.
- At the end of a match, if a blaster is not in sync, the screen and the announcer ask that player to
  reconnect. The victory screen follows as soon as the blaster answers, after 60 seconds, or when you
  press "Show results now".
- Background music from your own audio files in `data/music/`: it plays during the match, pauses with
  it and gets quieter while the announcer speaks. Muted by default on the TV page.

### Changed

- The guide and the on-screen messages explain how to switch a blaster on in Bluetooth mode (hold
  the trigger while pressing power).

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
