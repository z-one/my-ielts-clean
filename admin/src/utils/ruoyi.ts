export const getNormalPath = (path: string) => path.replace(/\/+/g, '/').replace(/\/$/, '') || '/'
