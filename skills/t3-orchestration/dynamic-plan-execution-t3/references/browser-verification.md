# T3 browser verification

Use this procedure in browser preflight and accepted browser checks. T3 supplies browser automation independently of a harness's own browser integration. Establish the selected child's actual tools; neither a model name nor the parent's tool menu proves access.

This is the **default UI verification path** (verification ladder Level 2 (Browser)). Desktop computer use is never a fallback for a failure in any stage below—record the failure as `NOT_READY`/`BLOCKED` instead.

## Discover in the child

Find the T3 tools by operation name: `preview_status`, `preview_open`, `preview_snapshot`, `preview_act`, and `t3_preview_close`. Read their live schemas; namespace spelling varies by harness (for example `t3-code.preview_status` or an MCP-prefixed name).

- Codex: use the exposed tool catalog/search. When tools are deferred behind `functions.exec`, search `ALL_TOOLS` by name/description and call the matching `tools` method. Native T3 tools may already be directly callable.
- Cursor: when `GetDynamicTools` is exposed, discover namespace `t3-code` with pattern `preview_`, then load the needed schemas, including `t3_preview_close`. Use the equivalent live discovery mechanism if the host differs.
- Try the named T3 operation once through the supported host mechanism before reporting it absent. An empty MCP resource list, missing Playwright package, missing native browser plugin, or absent tools in the initial short menu does not establish that T3 tools are missing. Record discovery attempts and actual missing-operation errors.

## Open, observe, interact, clean up

1. Call `preview_status`. `available:false` with `tabId:null` can mean no tab exists. Try `preview_open` before declaring the browser unavailable. For an accepted dev server use its environment-port target when supported; for a URL use the accepted URL. Create a dedicated owned tab with `reuseExistingTab:false`, retain its returned `tabId`, and pass it on subsequent calls. Serialize browser control and leave human-controlled tabs alone.
2. Call `preview_snapshot` with `includeImage:true` and `save:true`. Inspect the screenshot pixels as well as the accessibility tree. **Saving a PNG or receiving base64/text metadata is not viewing an image.** If the image is not delivered visually, open the returned `screenshotPath` with the child's image-capable tool: Codex `view_image`, Cursor's image-capable `Read`, or the live equivalent. With a composition tool, forward the actual image content block to its image-output helper instead of printing/stringifying the whole result. An inline image that is actually visible needs no second viewer call. Describe an observation from pixels to establish visual consumption.
3. Use fresh snapshot locators such as `aria-ref=<ref>` with `preview_act` for accepted clicks, typing and navigation. Observe the result with a fresh snapshot; refresh refs after a new snapshot or navigation. Text/DOM inspection can supplement visual evidence but cannot replace a required screenshot or UI interaction.
4. Attempt accepted cleanup even if observation or interaction fails. Close the dedicated tab with `t3_preview_close` and confirm its absence using status/list when supported. Report cleanup errors and any remaining tab ID. Preserve screenshot evidence before closing. Leave a tab open only when the accepted scope calls for it.

Discovery, opening, screenshot delivery, image viewing, interaction and cleanup are distinct stages. If an image viewer has not yet been tried, try it before declaring visual observation blocked. If the image path or viewer actually fails, record that exact failure; do not relabel a working browser as a missing browser tool. Stop affected checks at a real capability, permission, target or scope blocker. Use another browser only under the live host's fallback rules; do not install tools, widen access or substitute source review to manufacture a pass.

## Required evidence

Return the discovered operation names and discovery mechanism, owned tab ID and target, snapshot/artifact paths, how images were viewed and what was visibly observed, interaction calls and before/after results, and cleanup result. For a blocker, name the failing stage, attempted call and exact error; distinguish **not attempted** from **attempted and failed**. A required visual check remains BLOCKED if its screenshot cannot actually be viewed, even when DOM checks work.

The orchestrator checks this evidence before accepting READY or VERIFIED. A missing stage without a recorded failed attempt is an incomplete preflight/check, not proof that the child has no browser tools. Resolve it on the locked route within accepted scope before advancing. A genuine tool/runtime blocker stays NOT_READY/BLOCKED; this procedure grants no new verification actions or route switches.
