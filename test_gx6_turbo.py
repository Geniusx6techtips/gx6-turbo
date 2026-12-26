import unittest
from gx6_turbo import (GPU, Hardware, reference_hardware, parse_nvidia_smi,
                       parse_model_spec, plan_model, tensor_split_ratio,
                       classify_request, ResponseCache,
                       simulate_expert_cache, bench_endpoint,
                       model_size_gb, speed_ceiling_tok_s, quant_bytes)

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


if __name__ == "__main__":
    unittest.main()
