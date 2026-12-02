// Foto de la placa tomada en la camara, que pasa a la pantalla de alta sin volver a pedirla.
// Vive en memoria: solo dura la navegacion de /escanear a /alta/nuevo.
let draft: File | null = null;
export const setPlateDraft = (f: File | null) => { draft = f; };
export const takePlateDraft = (): File | null => { const f = draft; draft = null; return f; };
