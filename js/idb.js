// NOAH AI PROMPT LAB v1.0 — IndexedDB 이미지 보관 래퍼 (실패 시 localStorage 폴백은 호출부에서 처리)
const DB_NAME = 'noah_prompt_lab_media';
const STORE = 'images';
const DB_VERSION = 1;

let dbPromise = null;

function openDB() {
  if (dbPromise) return dbPromise;
  dbPromise = new Promise((resolve, reject) => {
    try {
      if (typeof indexedDB === 'undefined') { reject(new Error('IndexedDB 없음')); return; }
      const req = indexedDB.open(DB_NAME, DB_VERSION);
      const timer = setTimeout(() => reject(new Error('IndexedDB 열기 시간 초과')), 3000);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE);
      };
      req.onsuccess = () => { clearTimeout(timer); resolve(req.result); };
      req.onerror = () => { clearTimeout(timer); reject(req.error || new Error('IndexedDB 열기 실패')); };
      req.onblocked = () => { clearTimeout(timer); reject(new Error('IndexedDB 차단됨')); };
    } catch (e) { reject(e); }
  }).catch((e) => { dbPromise = null; throw e; });
  return dbPromise;
}

export async function idbPutImage(id, dataUrl) {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).put({ id, dataUrl, at: new Date().toISOString() }, id);
    tx.oncomplete = () => resolve(true);
    tx.onerror = () => reject(tx.error || new Error('저장 실패'));
    tx.onabort = () => reject(tx.error || new Error('저장 중단'));
  });
}

export async function idbGetImage(id) {
  try {
    const db = await openDB();
    return await new Promise((resolve) => {
      const tx = db.transaction(STORE, 'readonly');
      const req = tx.objectStore(STORE).get(id);
      req.onsuccess = () => resolve(req.result && req.result.dataUrl ? req.result.dataUrl : null);
      req.onerror = () => resolve(null);
    });
  } catch (e) { return null; }
}

export async function idbDeleteImage(id) {
  try {
    const db = await openDB();
    return await new Promise((resolve) => {
      const tx = db.transaction(STORE, 'readwrite');
      tx.objectStore(STORE).delete(id);
      tx.oncomplete = () => resolve(true);
      tx.onerror = () => resolve(false);
    });
  } catch (e) { return false; }
}
