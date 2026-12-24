## Summary

<!-- Briefly describe what this PR changes and why. -->

## Related Issue

<!-- e.g. Fixes #12 -->

## Verification Checklist

- [ ] Unit & safety tests pass (`$env:QT_QPA_PLATFORM='offscreen'; pytest tests/ -v`)
- [ ] Bytecode compilation succeeds (`python -m compileall -q app.py src tests`)
- [ ] No plaintext secrets or note contents are written to `config.json` or logs
- [ ] Mini Pad non-activating focus (`WS_EX_NOACTIVATE`) is preserved
- [ ] *(Optional)* Tested with physical tablet / stylus: `Model: ...`
