# dlight

Control a **Google dLight** desk lamp (model GLAMP001) from the command line, on your own network: on, off, brightness,
colour, slow fades, set times including sunset, and a calm "look here" signal.

## Why

It is a nice desk lamp with Wi-Fi inside, but the small program its owner once wrote for it was lost. Other people had already worked out how it talks (see Thanks). So this is a new small program: one Python file, no
packages, no account, and the lamp keeps the software it came with.

## How it was useful

- The lamp goes on in the morning and off at night by itself. The schedule started on a desktop computer and now runs on a small
  board that is always on. A set time is done once, so a hand on the lamp always wins until the next one.
- One key on a keypad runs `lamp toggle`. The lamp answers in about a third of a second.
- A program that waits for you, such as an AI assistant, can say so with light: the colour slowly changes, and later goes back
  to exactly what it was.

## What you need

- A Google dLight that is already on your Wi-Fi. This program can't put it there.
- Linux with systemd and Python 3.9 or newer (tested with 3.12).

## Start

    git clone https://github.com/thiagorobert/dlight && cd dlight
    ./install.sh        # for your user, no sudo: the command `lamp` and the timer files, not started yet
    lamp find           # finds the lamp by its network name and remembers it
    lamp status

`lamp` runs from this folder, so keep the folder where it is. `~/.local/bin` must be in your PATH.

    lamp on | off | toggle
    lamp bright N            1-100
    lamp warm N              0 = cool ... 100 = warm, or 2600-6000 in kelvin
    lamp fade N SECONDS [W]  slowly to brightness N (0 = off), and to warmth W if given
    lamp attention on | off  a visible change of colour, then back to exactly the state before
    lamp schedule            the set times that come next
    lamp info                model and versions

For set times, copy `schedule.example.txt` to `~/.config/lamp/schedule.txt`, change it, look at it with `lamp schedule`, then
`systemctl --user enable --now lamp.timer`. More about this, the signal and the lamp's language: [docs/details.md](docs/details.md).

Tests, no lamp needed: `python3 -m unittest discover tests`

## What it can't do

- Put the lamp on a Wi-Fi network, talk to it over USB, or change its firmware. The projects below do these.
- Protect the lamp: it has no password, so anyone on the same network can switch it.
- It was tried on one lamp, with the lamp's software 2.2.6.

## Thanks

The protocol was worked out by others. No code is copied from them:
[irishsmurf/dlight-client](https://github.com/irishsmurf/dlight-client),
[thekoma/dlight-homeassistant](https://github.com/thekoma/dlight-homeassistant),
[newz2000/dlight-hermes](https://github.com/newz2000/dlight-hermes),
[Dannyzen/open-dlight](https://github.com/Dannyzen/open-dlight).

Written with Claude (Anthropic's AI), which did most of the typing. Not a Google product and not affiliated with Google.
MIT license, see [LICENSE](LICENSE).
