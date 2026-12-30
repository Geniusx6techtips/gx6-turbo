import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import gx6_turbo
from gx6_turbo import (GPU, Hardware, reference_hardware, parse_nvidia_smi,
                       parse_model_spec, plan_model, tensor_split_ratio,
                       classify_request, ResponseCache,
                       simulate_expert_cache, bench_endpoint,
                       model_size_gb, speed_ceiling_tok_s, quant_bytes,
                       detect_os, is_windows, nvidia_smi_candidates,
                       parse_powershell_ram_bytes,
                       VERSION, DISPLAY_NAME, FORMER_NAME, COMMAND,
                       version_parts, clean_version,
                       compare_versions, is_newer, select_release_asset,
                       notes_summary, parse_release, fetch_latest_release,
                       update_check_due, format_update_notice,
                       download_asset, run_check_update, changelog_text,
                       GX_COLORS, render_card, render_table, format_status,
                       format_empty, format_error, format_loading, TIPS,
                       maybe_show_tip, about_text, explain_text,
                       render_profile, render_experts, render_bench,
                       gui_text_for, profile_dict)

HW = reference_hardware()  # RTX 3050 6GB + 8GB, 32GB RAM


class TestProfiler(unittest.TestCase):
    def test_parse_nvidia_smi(self):
        gpus = parse_nvidia_smi(
            "NVIDIA GeForce RTX 3050, 6144, 5120\n"
            "NVIDIA GeForce RTX 3050, 8192, 7168\n")
        self.assertEqual(len(gpus), 2)
        self.assertEqual(gpus[0].vram_gb, 6.0)
        self.assertEqual(gpus[1].vram_gb, 8.0)
        self.assertEqual(gpus[0].bandwidth_gbs, 168)  # 6GB variant
        self.assertEqual(gpus[1].bandwidth_gbs, 224)  # 8GB variant

    def test_parse_garbage(self):
        self.assertEqual(parse_nvidia_smi(""), [])
        self.assertEqual(parse_nvidia_smi("no gpu here"), [])


class TestPhysics(unittest.TestCase):
    def test_quant_sizes(self):
        self.assertAlmostEqual(model_size_gb(14.7, "q4_k_m"), 8.82, places=1)
        self.assertLess(quant_bytes("q2_k"), quant_bytes("q4_k_m"))
        with self.assertRaises(ValueError):
            quant_bytes("banana")

    def test_ceiling(self):
        # 224 GB/s reading 8.8 GB/token -> ~19 tok/s at 75% efficiency.
        self.assertAlmostEqual(speed_ceiling_tok_s(224, 8.8), 19.1, places=0)


class TestStrategy(unittest.TestCase):
    def test_14b_dense_splits_both(self):
        plan = plan_model(parse_model_spec("qwen2.5:14b"), HW)
        self.assertEqual(plan.strategy, "split-both-GPUs")
        self.assertIn("--tensor-split 0.43,0.57", plan.commands[0])
        self.assertIn("--spec-type draft-simple", plan.commands[0])
        self.assertGreater(plan.est_tok_s, 15)  # incl. speculative estimate

    def test_30b_moe_expert_offload(self):
        plan = plan_model(parse_model_spec("qwen3:30b-a3b"), HW)
        self.assertEqual(plan.strategy, "MoE-expert-offload")
        self.assertIn("--cpu-moe", plan.commands[0])
        self.assertGreater(plan.model_gb, HW.total_vram_gb)   # doesn't fit VRAM
        self.assertLess(plan.active_bytes_per_token_gb, 2.5)  # tiny active read

    def test_70b_dense_last_resort(self):
        plan = plan_model(parse_model_spec("llama3.1:70b"), HW)
        self.assertIn(plan.strategy,
                      ("layer-streaming (last resort)", "does-not-fit"))
        self.assertLess(plan.est_tok_s, 8)

    def test_small_model_fits_one(self):
        plan = plan_model(parse_model_spec("7b"), HW)
        self.assertEqual(plan.strategy, "fits-one-GPU")

    def test_tensor_split_ratio(self):
        self.assertEqual(tensor_split_ratio(HW), "0.43,0.57")

    def test_spec_parsing(self):
        m = parse_model_spec("30b-a3b")
        self.assertTrue(m.is_moe)
        self.assertEqual(m.active_b, 3.0)
        with self.assertRaises(ValueError):
            parse_model_spec("banana")


class TestRouterCache(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(classify_request("how is my GPU?")[0], "instant")
        self.assertEqual(classify_request("any videos waiting?")[0], "instant")
        self.assertEqual(classify_request("remind me tomorrow 9am")[0], "instant")
        self.assertEqual(classify_request(
            "explain why my render is slow and design a plan")[0], "big")
        self.assertEqual(classify_request("hello there")[0], "fast")

    def test_cache_normalised_and_ttl(self):
        c = ResponseCache(ttl_s=60)
        c.put("How is my GPU?", "fine")
        self.assertEqual(c.get("how is my gpu"), "fine")
        self.assertIsNone(c.get("something else"))
        c2 = ResponseCache(ttl_s=-1)
        c2.put("x", "y")
        self.assertIsNone(c2.get("x"))


class TestExpertCache(unittest.TestCase):
    def test_bigger_cache_higher_hit_rate(self):
        small = simulate_expert_cache(vram_budget_gb=1.0, tokens=8000)
        big = simulate_expert_cache(vram_budget_gb=8.0, tokens=8000)
        self.assertGreater(big["hit_rate"], small["hit_rate"])
        self.assertGreater(big["est_tok_s_ceiling"],
                           small["est_tok_s_ceiling"])

    def test_full_cache_all_hits_eventually(self):
        r = simulate_expert_cache(experts=16, experts_active=4,
                                  expert_size_gb=0.1, vram_budget_gb=4.0,
                                  tokens=8000)
        self.assertGreater(r["hit_rate"], 0.9)


class TestBench(unittest.TestCase):
    def test_mock_bench(self):
        r = bench_endpoint("http://127.0.0.1:11434", "qwen2.5:14b", mock=True)
        self.assertEqual(len(r["runs"]), 3)
        self.assertGreater(r["avg_tok_s"], 0)


class TestWindows(unittest.TestCase):
    """Windows support (v1.1) — mocked, runs on Linux CI."""

    def test_os_detection(self):
        self.assertEqual(detect_os("Windows"), "windows")
        self.assertEqual(detect_os("win32"), "windows")
        self.assertEqual(detect_os("Linux"), "linux")
        self.assertTrue(is_windows("Windows"))
        self.assertFalse(is_windows("Linux"))

    def test_nvidia_smi_candidates_windows(self):
        cands = nvidia_smi_candidates("windows")
        self.assertIn(r"C:\Windows\System32\nvidia-smi.exe", cands)
        self.assertIn("nvidia-smi.exe", cands)
        self.assertEqual(nvidia_smi_candidates("linux"), ["nvidia-smi"])

    def test_powershell_ram_parse(self):
        # 32 GiB in bytes, as Get-CimInstance prints it.
        self.assertEqual(parse_powershell_ram_bytes("34359738368\r\n"), 32.0)
        self.assertEqual(parse_powershell_ram_bytes(""), 0.0)
        self.assertEqual(parse_powershell_ram_bytes("no numbers here"), 0.0)

    def test_windows_plan_commands(self):
        plan = plan_model(parse_model_spec("qwen3:30b-a3b"), HW,
                          os_name="windows")
        llama = plan.commands[0]
        self.assertIn("llama-server.exe", llama)
        self.assertIn(r".\models\Qwen3-30B-A3B-Q4_K_M.gguf", llama)
        self.assertIn(r".\models\Qwen3-0.6B-Q4_K_M.gguf", llama)
        self.assertIn("--cpu-moe", llama)  # flags identical to Linux
        self.assertIn("--tensor-split 0.43,0.57", llama)
        joined = "\n".join(plan.commands)
        self.assertIn('$env:OLLAMA_FLASH_ATTENTION="1"', joined)
        self.assertIn('$env:OLLAMA_KEEP_ALIVE="-1"; ollama serve', joined)
        self.assertIn("ollama run qwen3:30b-a3b", joined)
        self.assertNotIn("OLLAMA_FLASH_ATTENTION=1 OLLAMA", joined)
        self.assertTrue(any("PowerShell" in n for n in plan.notes))

    def test_linux_plan_unchanged(self):
        plan = plan_model(parse_model_spec("qwen3:30b-a3b"), HW,
                          os_name="linux")
        self.assertIn("llama-server -m Qwen3-30B-A3B-Q4_K_M.gguf",
                      plan.commands[0])
        self.assertNotIn(".exe", plan.commands[0])
        self.assertIn("OLLAMA_FLASH_ATTENTION=1", plan.commands[1])

    def test_windows_hardware_os_propagates(self):
        hw = reference_hardware("windows")
        self.assertEqual(hw.os_name, "windows")
        plan = plan_model(parse_model_spec("qwen2.5:14b"), hw)
        self.assertIn("llama-server.exe", plan.commands[0])


RELEASE_JSON = {
    "tag_name": "v1.4.0",
    "name": "Boost GX6 1.4.0",
    "body": "## What's new\n\n- **Update check** built in\n- Faster `plan`\n",
    "html_url": "https://github.com/Geniusx6techtips/gx6-turbo/releases/tag/v1.4.0",
    "assets": [
        {"name": "SHA256SUMS.txt", "size": 200,
         "browser_download_url": "https://github.com/x/SHA256SUMS.txt"},
        {"name": "gx6-turbo-1.4.0-setup.exe", "size": 123456,
         "browser_download_url": "https://github.com/x/gx6-turbo-1.4.0-setup.exe"},
        {"name": "gx6-turbo_1.4.0_all.deb", "size": 23456,
         "browser_download_url": "https://github.com/x/gx6-turbo_1.4.0_all.deb"},
    ],
}


class TestUpdaterVersions(unittest.TestCase):
    """Update check (v1.2) — same rules as the GX6 Find updater."""

    def test_version_parts(self):
        self.assertEqual(version_parts("v1.10"), (1, 10))
        self.assertEqual(version_parts("1.10.1"), (1, 10, 1))
        self.assertEqual(version_parts("V1.2-beta"), (1, 2))
        self.assertIsNone(version_parts("banana"))
        self.assertIsNone(version_parts(""))
        self.assertIsNone(version_parts(None))
        self.assertEqual(clean_version("v1.2.0"), "1.2.0")

    def test_compare_versions(self):
        self.assertGreater(compare_versions("1.10", "1.9"), 0)   # numeric
        self.assertGreater(compare_versions("1.2.1", "1.2"), 0)
        self.assertEqual(compare_versions("1.2", "v1.2.0"), 0)
        self.assertLess(compare_versions("1.1.0", "1.2.0"), 0)
        self.assertIsNone(compare_versions("banana", "1.2"))
        self.assertTrue(is_newer("v1.3.0", "1.2.0"))
        self.assertFalse(is_newer("v1.2.0", "1.2.0"))
        self.assertFalse(is_newer("v1.1.0", "1.2.0"))


class TestUpdaterReleaseParsing(unittest.TestCase):
    def test_parse_release_picks_platform_asset(self):
        linux = parse_release(RELEASE_JSON, os_name="linux")
        self.assertEqual(linux["version"], "1.4.0")
        self.assertEqual(linux["asset"]["name"], "gx6-turbo_1.4.0_all.deb")
        windows = parse_release(json.dumps(RELEASE_JSON), os_name="windows")
        self.assertEqual(windows["asset"]["name"],
                         "gx6-turbo-1.4.0-setup.exe")
        self.assertIn("Update check", notes_summary(linux["notes"]))

    def test_parse_release_rejects_garbage(self):
        self.assertIsNone(parse_release("not json"))
        self.assertIsNone(parse_release({}))
        self.assertIsNone(parse_release({"tag_name": "nightly"}))
        self.assertIsNone(parse_release(None))

    def test_asset_selection_rules(self):
        assets = RELEASE_JSON["assets"]
        self.assertEqual(select_release_asset(assets, "linux")["name"],
                         "gx6-turbo_1.4.0_all.deb")
        self.assertEqual(select_release_asset(assets, "windows")["name"],
                         "gx6-turbo-1.4.0-setup.exe")
        # No installer for the platform -> None, never the wrong one.
        self.assertIsNone(select_release_asset(assets[:1], "linux"))
        self.assertIsNone(select_release_asset([], "windows"))
        # Non-https URLs never count.
        http_only = [{"name": "gx6-turbo_9.9_all.deb",
                      "browser_download_url": "http://evil.example/x.deb"}]
        self.assertIsNone(select_release_asset(http_only, "linux"))

    def test_notes_summary_strips_markdown_and_caps(self):
        body = "# Title\n\n- **Bold** point with `code` and [link](https://x)\n" \
               + "\n".join(f"- line {i}" for i in range(20))
        summary = notes_summary(body)
        self.assertIn("• Bold point with code and link", summary)
        self.assertNotIn("**", summary)
        self.assertTrue(summary.endswith("…"))
        self.assertEqual(notes_summary(""), "")

    def test_notice_shows_version_notes_and_link(self):
        release = parse_release(RELEASE_JSON, os_name="linux")
        notice = format_update_notice(release, current="1.3.0")
        self.assertIn("1.4.0 is available (you have 1.3.0)", notice)
        self.assertIn("Update check", notice)
        self.assertIn("gx6-turbo_1.4.0_all.deb", notice)
        self.assertIn("Nothing is installed automatically", notice)


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class TestUpdaterNetwork(unittest.TestCase):
    def test_fetch_ok_and_errors_never_raise(self):
        ok = lambda req, timeout=None: _FakeResponse(
            json.dumps(RELEASE_JSON).encode())
        release, error = fetch_latest_release(os_name="linux", opener=ok)
        self.assertIsNone(error)
        self.assertEqual(release["version"], "1.4.0")

        def http_error(code):
            def opener(req, timeout=None):
                raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
            return opener
        for code, needle in ((403, "rate-limiting"), (429, "rate-limiting"),
                             (404, "No Boost GX6 release")):
            release, error = fetch_latest_release(opener=http_error(code))
            self.assertIsNone(release)
            self.assertIn(needle, error)

        def offline(req, timeout=None):
            raise urllib.error.URLError("no route")
        release, error = fetch_latest_release(opener=offline)
        self.assertIsNone(release)
        self.assertIn("internet connection", error)

    def test_check_due_throttle_and_opt_out(self):
        now = 1_000_000.0
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GX6_TURBO_NO_UPDATE_CHECK", None)
            self.assertTrue(update_check_due({}, now=now))
            self.assertFalse(update_check_due(
                {"last_check": now - 3600}, now=now))
            self.assertTrue(update_check_due(
                {"last_check": now - 25 * 3600}, now=now))
        with mock.patch.dict(os.environ,
                             {"GX6_TURBO_NO_UPDATE_CHECK": "1"}):
            self.assertFalse(update_check_due({}, now=now))

    def test_download_asset_size_checked(self):
        payload = b"x" * 1000
        asset = {"name": "gx6-turbo_1.4.0_all.deb", "size": len(payload),
                 "url": "https://github.com/x/gx6-turbo_1.4.0_all.deb"}
        with tempfile.TemporaryDirectory() as tmp:
            saved = download_asset(
                asset, tmp,
                opener=lambda req, timeout=None: _FakeResponse(payload))
            self.assertEqual(saved.read_bytes(), payload)
            # Wrong size -> refused, no .part left behind.
            bad = dict(asset, size=999)
            with self.assertRaises(ValueError):
                download_asset(
                    bad, tmp,
                    opener=lambda req, timeout=None: _FakeResponse(payload))
            self.assertFalse((Path(tmp) / (asset["name"] + ".part")).exists())
        with self.assertRaises(ValueError):
            download_asset({"name": "x.deb", "url": "http://evil/x.deb"},
                           tempfile.gettempdir())

    def test_check_update_up_to_date_and_newer(self):
        current = dict(RELEASE_JSON, tag_name=f"v{VERSION}")
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ,
                                {"GX6_TURBO_UPDATE_STATE":
                                 str(Path(tmp) / "state.json")}), \
                mock.patch.object(gx6_turbo, "fetch_latest_release",
                                  return_value=(parse_release(current,
                                                              "linux"),
                                                None)):
            out = io.StringIO()
            self.assertEqual(run_check_update(out=out), 0)
            self.assertIn("up to date", out.getvalue())

        newer = parse_release(RELEASE_JSON, "linux")
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ,
                                {"GX6_TURBO_UPDATE_STATE":
                                 str(Path(tmp) / "state.json")}), \
                mock.patch.object(gx6_turbo, "fetch_latest_release",
                                  return_value=(newer, None)), \
                mock.patch.object(gx6_turbo, "download_asset",
                                  return_value=Path(tmp) /
                                  "gx6-turbo_1.4.0_all.deb") as dl:
            out = io.StringIO()
            # No --download and not a tty in tests: offers, downloads nothing.
            self.assertEqual(run_check_update(out=out), 0)
            self.assertIn("1.4.0 is available", out.getvalue())
            dl.assert_not_called()
            # Explicit --download: downloads, prints install step, runs nothing.
            out = io.StringIO()
            self.assertEqual(
                run_check_update(download=True, download_dir=tmp, out=out), 0)
            dl.assert_called_once()
            self.assertIn("Downloaded:", out.getvalue())
            self.assertIn("never installs updates by itself", out.getvalue())

    def test_changelog_available(self):
        text = changelog_text()
        self.assertIn("Changelog", text)


if __name__ == "__main__":
    unittest.main()


class TestDesignSystem(unittest.TestCase):
    """v1.3 GX design system: cards/tables/states/a11y/tips/about/GUI."""

    def setUp(self):
        gx6_turbo._PLAIN = False
        gx6_turbo._NO_COLOR = False

    def tearDown(self):
        gx6_turbo._PLAIN = False
        gx6_turbo._NO_COLOR = False

    def test_version_is_130(self):
        self.assertEqual(VERSION, "1.3.0")

    def test_display_name_boost_gx6_alias_note(self):
        # v1.3.0 rename: display name only, same app.
        self.assertEqual(DISPLAY_NAME, "Boost GX6")
        self.assertEqual(FORMER_NAME, "GX6 Turbo")
        about = about_text()
        self.assertIn("About Boost GX6 1.3.0", about)
        self.assertIn("Formerly", about)
        self.assertIn("GX6 Turbo", about)          # alias note
        self.assertIn("stays gx6-turbo", about)
        self.assertIn("GeniusX6 (Adhip Pandey)", about)  # credit stays
        self.assertIn("Boost GX6 in simple English", explain_text())
        self.assertIn("About Boost GX6", gui_text_for("about"))
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            self.assertEqual(gx6_turbo.main(["version"]), 0)
        self.assertIn("Boost GX6 1.3.0", out.getvalue())
        self.assertIn("GeniusX6 (Adhip Pandey)", out.getvalue())

    def test_command_repo_and_updater_assets_unchanged(self):
        # Identifiers installed copies/updater depend on do not rename.
        self.assertEqual(COMMAND, "gx6-turbo")
        self.assertIn("Geniusx6techtips/gx6-turbo",
                      gx6_turbo.UPDATE_API_URL)
        self.assertIn("Geniusx6techtips/gx6-turbo",
                      gx6_turbo.RELEASES_PAGE_URL)
        linux = parse_release(RELEASE_JSON, os_name="linux")
        windows = parse_release(RELEASE_JSON, os_name="windows")
        self.assertEqual(linux["asset"]["name"],
                         "gx6-turbo_1.4.0_all.deb")
        self.assertEqual(windows["asset"]["name"],
                         "gx6-turbo-1.4.0-setup.exe")
        notice = format_update_notice(linux, current="1.3.0")
        self.assertIn("Boost GX6 1.4.0 is available", notice)
        self.assertIn("gx6-turbo check-update", notice)

    def test_gx_palette_matches_banner(self):
        self.assertEqual(GX_COLORS["gx-black"], "#070A12")
        self.assertEqual(GX_COLORS["red"], "#E8262D")
        self.assertEqual(GX_COLORS["amber"], "#FACC15")

    def test_card_and_table(self):
        card = render_card("Title", rows=[("Key", "value")],
                           sections=[("Head", ["line"])], footer="foot")
        self.assertIn("Title", card)
        self.assertIn("Key", card)
        self.assertIn("╭", card)
        table = render_table(["A", "B"], [["1", "22"], ["333", "4"]])
        self.assertIn("333", table)
        self.assertIn("EMPTY", render_table(["A"], []))

    def test_plain_mode_is_ascii_and_labelled(self):
        gx6_turbo._PLAIN = True
        card = render_card("T — x", rows=[("K", "a — b …")])
        card.encode("ascii")  # raises if any non-ASCII slips through
        self.assertNotIn("╭", card)
        self.assertTrue(format_status("ok", "done").startswith("[OK]"))
        self.assertTrue(format_error("bad").startswith("[ERROR]"))
        self.assertTrue(format_empty("none").startswith("[EMPTY]"))
        self.assertTrue(format_loading("wait").startswith("[...]"))

    def test_status_never_colour_alone(self):
        for kind, label in (("ok", "OK:"), ("warn", "WARNING:"),
                            ("error", "ERROR:"), ("empty", "EMPTY:")):
            self.assertIn(label, format_status(kind, "msg"))

    def test_no_colour_env(self):
        fake_tty = mock.Mock()
        fake_tty.isatty.return_value = True
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(gx6_turbo.colour_enabled(fake_tty))
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(gx6_turbo.colour_enabled(fake_tty))
            self.assertFalse(gx6_turbo.colour_enabled(io.StringIO()))

    def test_one_time_tip_shows_once(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ,
                                {"GX6_TURBO_TIPS_STATE":
                                 str(Path(tmp) / "tips.json")}):
            os.environ.pop("GX6_TURBO_NO_TIPS", None)
            out = io.StringIO()
            self.assertTrue(maybe_show_tip("plan", stream=out, force=True))
            self.assertIn("TIP", out.getvalue())
            out2 = io.StringIO()
            self.assertFalse(maybe_show_tip("plan", stream=out2))
            self.assertEqual(out2.getvalue(), "")
            with mock.patch.dict(os.environ, {"GX6_TURBO_NO_TIPS": "1"}):
                self.assertFalse(maybe_show_tip("bench", stream=io.StringIO(),
                                                force=True))

    def test_about_and_explain(self):
        about = about_text()
        self.assertIn("GeniusX6 (Adhip Pandey)", about)
        self.assertIn("MIT", about)
        self.assertIn("not affiliated", about)
        self.assertIn("physics", explain_text())

    def test_renderers_and_empty_gpu_state(self):
        self.assertIn("RTX 3050", render_profile(HW))
        empty = render_profile(Hardware(gpus=[], ram_gb=16.0))
        self.assertIn("EMPTY", empty)
        self.assertIn("No NVIDIA GPU", empty)
        self.assertIn("Hit rate", render_experts(simulate_expert_cache()))
        bench = render_bench(bench_endpoint("http://x", "m", mock=True))
        self.assertIn("mock", bench)
        self.assertIn("Run 1", bench)

    def test_gui_text_headless_and_bad_action(self):
        self.assertIn("About Boost GX6", gui_text_for("about"))
        self.assertIn("simple English", gui_text_for("explain"))
        with self.assertRaises(ValueError):
            gui_text_for("banana")

    def test_cli_json_still_machine_readable_and_errors_clean(self):
        with mock.patch.dict(os.environ,
                             {"GX6_TURBO_NO_UPDATE_CHECK": "1",
                              "GX6_TURBO_NO_TIPS": "1"}):
            out = io.StringIO()
            with mock.patch("sys.stdout", out):
                rc = gx6_turbo.main(["profile", "--reference", "--json"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out.getvalue())["total_vram_gb"],
                             14.0)
            err = io.StringIO()
            with mock.patch("sys.stderr", err):
                rc = gx6_turbo.main(["plan", "--model", "banana"])
            self.assertEqual(rc, 2)
            self.assertIn("ERROR:", err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())
