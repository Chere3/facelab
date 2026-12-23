"""Ejercita las dependencias fijadas en uv.lock tal como las usa facelab, sin descargar modelos ni pesos."""
from __future__ import annotations
import importlib
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
MODULES = sorted(p.stem for p in (Path(__file__).resolve().parents[1] / "facelab").glob("*.py") if p.stem != "__init__")


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name):
    importlib.import_module(f"facelab.{name}")


def test_segmentation_with_untrained_segformer(monkeypatch):
    from transformers import SegformerConfig, SegformerForSemanticSegmentation, SegformerImageProcessor
    from facelab import parsing
    config = SegformerConfig(num_labels=len(parsing.LABELS), depths=[1, 1, 1, 1], hidden_sizes=[8, 16, 24, 32],
                             num_attention_heads=[1, 1, 1, 1], decoder_hidden_size=16)
    model = SegformerForSemanticSegmentation(config).eval()
    monkeypatch.setattr(parsing, "_model", lambda: (SegformerImageProcessor(size={"height": 64, "width": 64}), model))
    lab = parsing.segment(np.full((50, 40, 3), 120, np.uint8))
    assert lab.shape == (50, 40) and lab.dtype == np.uint8 and lab.max() < len(parsing.LABELS)


def test_mediapipe_reads_an_image():
    import mediapipe as mp
    from facelab.landmarks import vision
    rgb = np.arange(48, dtype=np.uint8).reshape(4, 4, 3)
    assert np.array_equal(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb).numpy_view(), rgb)
    assert vision.FaceLandmarker and vision.FaceLandmarkerOptions


def test_onnxruntime_runs_a_graph():
    import onnxruntime
    from onnx import TensorProto, helper
    value = lambda name: helper.make_tensor_value_info(name, TensorProto.FLOAT, [2])
    graph = helper.make_graph([helper.make_node("Add", ["x", "x"], ["y"])], "doble", [value("x")], [value("y")])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8)
    session = onnxruntime.InferenceSession(model.SerializeToString(), providers=["CPUExecutionProvider"])
    assert session.run(None, {"x": np.array([1, 2], np.float32)})[0].tolist() == [2, 4]


def test_face_models_are_importable():
    import face_alignment
    from insightface.app import FaceAnalysis
    assert face_alignment.LandmarksType.TWO_D and callable(face_alignment.FaceAlignment) and callable(FaceAnalysis)


def test_api_answers(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from facelab import serve
    monkeypatch.setattr(serve, "OUT_DIR", tmp_path)
    client = TestClient(serve.app)
    assert client.get("/api/feed").json() == []
    assert client.post("/analyze").status_code == 422  # falta la foto: valida el formulario sin analizar nada
