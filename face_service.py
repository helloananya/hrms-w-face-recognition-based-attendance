import base64
import os

import cv2
import faiss
import numpy as np
from insightface.app import FaceAnalysis


class FaceService:
    def __init__(self, model_name="buffalo_l", threshold=0.4):
        self.threshold = threshold
        self.model = FaceAnalysis(name=model_name, providers=["CPUExecutionProvider"])
        self.model.prepare(ctx_id=-1, det_size=(640, 640))
        self.index = None
        self.id_map = []
        print(f"ArcFace model '{model_name}' loaded")

    # ── Image decode ──────────────────────────────────────────────────

    def _decode(self, data):
        """Decode base64 string or raw bytes into a BGR numpy image."""
        if isinstance(data, str):
            if "," in data:
                data = data.split(",", 1)[1]
            data = base64.b64decode(data)
        arr = np.frombuffer(data, np.uint8)
        return cv2.imdecode(arr, cv2.IMREAD_COLOR)

    # ── Embedding extraction ──────────────────────────────────────────

    def get_embedding(self, image_data):
        """Return (512-d embedding, bbox_list) for the largest face, or (None, None)."""
        img = self._decode(image_data)
        if img is None:
            return None, None
        faces = self.model.get(img)
        if not faces:
            return None, None
        face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        return face.embedding, face.bbox.tolist()

    # ── Face crop for thumbnails ──────────────────────────────────────

    def crop_face(self, image_data, bbox, size=200, padding=40):
        img = self._decode(image_data)
        if img is None:
            return None
        h, w = img.shape[:2]
        x1, y1 = max(0, int(bbox[0]) - padding), max(0, int(bbox[1]) - padding)
        x2, y2 = min(w, int(bbox[2]) + padding), min(h, int(bbox[3]) + padding)
        crop = img[y1:y2, x1:x2]
        crop = cv2.resize(crop, (size, size))
        _, buf = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return buf.tobytes()

    def save_face_photo(self, image_bytes, employee_id, save_dir="static/faces"):
        os.makedirs(save_dir, exist_ok=True)
        path = os.path.join(save_dir, f"{employee_id}.jpg")
        with open(path, "wb") as f:
            f.write(image_bytes)
        return path

    # ── FAISS index management ────────────────────────────────────────

    def build_index(self, pairs):
        """Build FAISS index from list of (embedding_bytes, employee_id)."""
        self.index = faiss.IndexFlatIP(512)
        self.id_map = []
        if not pairs:
            return
        vecs = []
        for emb_bytes, eid in pairs:
            vecs.append(np.frombuffer(emb_bytes, dtype=np.float32))
            self.id_map.append(eid)
        mat = np.array(vecs, dtype="float32")
        faiss.normalize_L2(mat)
        self.index.add(mat)

    def add_to_index(self, embedding, employee_id):
        if self.index is None:
            self.index = faiss.IndexFlatIP(512)
            self.id_map = []
        vec = np.array([embedding], dtype="float32")
        faiss.normalize_L2(vec)
        self.index.add(vec)
        self.id_map.append(employee_id)

    def search(self, embedding):
        """Return (employee_id, score) or (None, score)."""
        if self.index is None or self.index.ntotal == 0:
            return None, 0.0
        vec = np.array([embedding], dtype="float32")
        faiss.normalize_L2(vec)
        scores, indices = self.index.search(vec, 1)
        score, idx = float(scores[0][0]), int(indices[0][0])
        if score >= self.threshold and 0 <= idx < len(self.id_map):
            return self.id_map[idx], score
        return None, score

    # ── Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def embedding_to_bytes(embedding):
        return np.array(embedding, dtype=np.float32).tobytes()
