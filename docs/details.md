# dlight: the details

## Schedule

    cp schedule.example.txt ~/.config/lamp/schedule.txt     # then edit it
    lamp schedule                                           # check
    systemctl --user enable --now lamp.timer                # start;  disable --now  stops it

- Each set time is done once. In between the lamp is left alone, so what you change by hand stays until the next set time.
- After the computer was off, only the newest missed time is done: the lamp gets the state that belongs to now.
- If the lamp does not answer, it is tried once a minute for 10 minutes, then given up. See `journalctl --user -u lamp.service`.
- Set times run while you are logged in. For a computer nobody logs in to: `loginctl enable-linger`.
- Sunrise and sunset are worked out on your computer from the `place` line.

## Attention signal

For programs that wait for you. `lamp attention on` goes in 4 seconds to cool white and brighter (a cool lamp goes warm instead).
`lamp attention off` goes back. Nothing happens while the lamp is off or in the `quiet` hours. The signal ends by itself after
30 minutes, at the start of the quiet hours and at a set time; this needs `lamp.timer` running.

If you switch the lamp off and on *at the lamp* during a signal, it comes back in the signal's colour; `lamp attention off` or
`lamp toggle` still brings the old one back.

## What the lamp speaks

- It announces itself by mDNS as `GLAMP_<id>._ged7._tcp.local`, with versions and hardware address in the TXT record.
- TCP port 3333, one connection at a time. The question is one JSON object: `commandId`, `deviceId` (the `<id>` above),
  `commandType` and `commands`. The answer is a 4-byte length (big-endian) and JSON.
- `QUERY_DEVICE_INFO` and `QUERY_DEVICE_STATES` ask. `EXECUTE` takes a list of `{"on": true}`, `{"brightness": 1-100}` and
  `{"color": {"temperature": 2600-6000}}`, done in order.
- Seen on software 2.2.6: brightness or colour switches the lamp on, even in one object with `"on": false`, so "off" goes last.
  Colours are cut to steps of 100 K. An answer takes about 0.15 s. The lamp keeps brightness and colour while off.
- There is no password: anyone on the same network can control the lamp.

Not covered: putting the lamp on a new Wi-Fi, USB, and other firmware. The projects below do these. One of them warns not to connect
the lamp's 24 V plug and a computer's USB port at the same time, because the lamp may feed current into the computer.
