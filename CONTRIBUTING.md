# Contributing

Thanks for helping! The most valuable contributions right now:

1. **Drive reports.** A drive or USB adapter is not detected or shows odd values? Open an issue using the
   *Bug report / unsupported drive* template and attach the output of
   `sudo smartctl -x -j /dev/sdX` (add `-d sat`, `-d sntrealtek`, `-d sntjmicron` … for USB adapters).
   Serial numbers can be removed.
2. **Distribution feedback.** Does it start and install on your distribution? Please say which one and which GTK version.
3. **Code.** Pull requests are welcome. Keep changes small and focused.

## Development

```bash
./jsdp                                       # run from the source folder
python3 -m unittest discover -s tests        # run the tests
./jsdp --file docs/demo/demo_en.txt          # try the UI with demo data
```

* The source strings in the code are German; English translations live in `jsdriveprobe/i18n.py`.
  New user-visible texts need an entry there.
* The own analysis is in `jsdriveprobe/smartbackend.py` (`assess()` computes health and notes).
* Code is licensed under GPL-3.0-or-later; by contributing you agree to this license.
