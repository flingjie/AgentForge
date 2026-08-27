# Task Spec: Review Tightly Coupled Modules

## Known Issues

1. Circular coupling through private APIs: `module_a` imports `module_b._apply_discount` and `module_b` imports `module_a._save_order_to_db`.
2. Mixed concerns: both modules hardcode the DB connection string and inline SQL instead of sharing a data-access layer.
3. Unsafe deserialization: `module_b.process_order` calls `eval()` on data read from the database.
