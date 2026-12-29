# TRYX Panorama — Protocol & Architecture Notes

Technical reference for the TRYX Panorama AIO liquid cooler embedded Android display module (`18d1:2d03`).

## 1. Hardware & USB Interfaces
- **USB VID:PID:** `18d1:2d03` (Google Android Open Accessory + CDC ACM Serial composite device)
- **Interfaces:**
  - **ADB (`usb_device`):** Used to push converted GIF animations to `/sdcard/pcMedia/`, read logs (`/sdcard/catchlog/log/home_log.txt`), and sync timezone (`persist.sys.timezone`).
  - **CDC ACM Serial (`/dev/ttyACM*` @ `115200` baud):** Used by `tryx-panorama-daemon.py` for handshake, display/pump configuration, and 1 Hz live sensor telemetry.
- **Display Specs:** 6.5-inch curved AMOLED (`500x250` landscape canvas rotated `270` degrees in firmware, `20 fps` GIF playback).

## 2. Serial Packet Framing (`0x5A` Protocol)
Every message sent over `/dev/ttyACM*` is framed with a `0x5A 0x00 0x00` header, byte-stuffed UTF-8 payload, and `0x5A` footer:
- `0x5A` inside payload -> `0x5B 0x01`
- `0x5B` inside payload -> `0x5B 0x02`

### HTTP-Style Envelope
```text
POST <conn|config|all\(> 1\r\n
 SeqNumber=<seq>\r\n
 AckNumber=<ack>\r\n
 ContentLength=<utf8_byte_len + 1 \vert{} -1>\r\n
 ContentType=<json \vert{} -1>\r\n
 \r\n
 <json_body>\r\)n
```

### Commands
1. **`POST conn 1`** (`seq=0, ack=-1`, empty body): Opens the session with `SerialService` on the cooler.
2. **`POST config 1`** (`seq=N, ack=-1`, JSON body): Configures screen brightness, rotation (`270`), active media filename (`/sdcard/pcMedia/<file>.gif`), text hex color, raindrops shader (`"Smoke"` + `opacity` `0-100`), `sysinfoDisplay` metrics (up to 3), hardware spec strings, and `fanLCD` Smart/Fixed pump & fan curves.
3. **`POST all 1`** (`seq=-1, ack=N`, JSON body, sent every `1s`): Streams live CPU/GPU temperatures, utilization %, CPU clock MHz, and RAM usage.

## 3. Useful Troubleshooting Commands
- **Check service logs:** `journalctl --user -u tryx-panorama-360.service -n 30 --no-pager`
- **Check cooler-side receiver logs:** `adb shell "tail -n 30 /sdcard/catchlog/log/home_log.txt"`
- **Verify serial port & permissions:** `ls -l /dev/ttyACM*`
- **Reload daemon config immediately:** `systemctl --user reload tryx-panorama-360.service`
