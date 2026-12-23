# X0 First CI Run Record

- **Status:** **written, locally validated, NOT RUN on GitHub**
- **Reason:** Pushing branch `proof/x0` and dispatching `proof-matrix.yml` were not authorized in the X0 launch prompt (D-38 / `00-CONTEXT.md` §2).
- **Workflow file:** `.github/workflows/proof-matrix.yml`

## How to Run the First CI Canary

1. Push branch `proof/x0`:
   ```bash
   git push -u origin proof/x0
   ```
2. Dispatch the canary run across all 35 cells:
   ```bash
   gh workflow run proof-matrix.yml --ref proof/x0 \
     -f product_ref=proof/x0 \
     -f suite_ref=proof/x0 \
     -f areas=canary \
     -f dataset_label=x0-canary \
     -f include_canaries=true
   ```
3. Watch the run and confirm all 35 planned cells report in `$GITHUB_STEP_SUMMARY` with zero missing cells:
   ```bash
   gh run list --workflow proof-matrix.yml --limit 5
   gh run watch <RUN_ID>
   ```
4. Record the run URL, runner image versions, and per-cell observed tool versions back into this file.
