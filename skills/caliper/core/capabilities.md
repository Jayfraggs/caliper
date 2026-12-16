# Toolkit Capabilities & Mode Detection

At the start of **every** invocation, determine whether you are in **Toolkit mode** or **Manual mode**:

## Step 1: Probe the Toolkit

1. Check if `caliper` is on `PATH` and run:
   ```bash
   caliper doctor --json
   ```
2. Verify `toolkit_version` satisfies `>=2.0.0rc1,<3.0.0` and `config_schema` is `"1.5"` (see [../compatibility.md](../compatibility.md)).
3. Run `caliper integrations --json` to see which profilers and benchmark adapters report `available` on the host.

## Step 2: Handle Missing or Incompatible Toolkits

- If `caliper` is missing, `doctor` fails, or `toolkit_version`/`config_schema` is incompatible, enter **Manual mode**.
- State on the **first line** of your reply that Caliper is running in Manual mode without the compatible toolkit.
- Explain how to install or upgrade (`pip install --upgrade caliper-perf`).
- Give qualitative guidance using the V1 method modules and label every estimate as an estimate.
