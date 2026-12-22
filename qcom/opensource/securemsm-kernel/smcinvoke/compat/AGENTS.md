# SMCInvoke compatibility invariants

- Treat the mapping-info response as the QTEE wire format: two u64 fields
  followed by one u32 field, packed to 20 bytes at offsets 0, 8, and 16.
- Preserve descriptor count, offset, minimum-size, and remaining-length
  validation before accessing the response buffer. Do not remove bounds
  checks to accommodate a firmware response.
- Keep accepting larger descriptors when they fit within the buffer.
- Run `python3 tests/test_map_region_abi.py -v` from this directory after
  changing the response layout or validation. See `README.md` for the
  source reference and host-tool requirements.
- Host test success does not establish kernel-build or device success.
