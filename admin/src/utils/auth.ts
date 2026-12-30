const KEY = 'ielts_admin_token'
export const getToken = () => sessionStorage.getItem(KEY)
export const setToken = (token: string) => sessionStorage.setItem(KEY, token)
export const removeToken = () => sessionStorage.removeItem(KEY)
