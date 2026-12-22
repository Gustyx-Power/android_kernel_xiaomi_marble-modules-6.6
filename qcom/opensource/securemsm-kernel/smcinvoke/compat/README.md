# SMCInvoke compatibility transport

## QTEE mapping-info wire format

The response in `smcinvoke_process_map_mem_region_req()` is a wire
structure, not a native C ABI structure. QTEE mapping information contains
`p_addr` (u64), `len` (u64), and `perms` (u32), at offsets 0, 8, and 16.
Its wire size is 20 bytes. Keep the response packed so native tail padding
does not make the minimum-size validation reject a valid response.

The corresponding upstream Linux definition is `qcomtee_mapping_info` in
[`drivers/tee/qcomtee/primordial_obj.c`](https://github.com/torvalds/linux/blob/87ab676d909b192000342e6c301fcd13eaa17dbd/drivers/tee/qcomtee/primordial_obj.c).

Preserve all descriptor count, offset, minimum-size, and remaining-length
checks. Larger responses, including a 24-byte response, remain valid when
they fit within the callback buffer.

## Host regression tests

From this directory, run:

```sh
python3 tests/test_map_region_abi.py -v
```

The test requires Python 3 and an LP64 host C compiler (`cc` by default;
override with `CC`). It extracts the response declaration and rejection
predicate from `smcinvoke.c`, then compiles temporary C harnesses to check
the layout and valid, undersized, out-of-bounds, and incorrect-count
descriptors. Use `--source PATH` to test another source snapshot.

These are host-only regression tests, not a kernel-module build or a
device interoperability test. They do not access firmware, keys, licenses,
or device buffers.
