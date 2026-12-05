import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, errorMessage, TOKEN_KEY, USER_KEY } from '../lib/api'
import { permissionsFromToken } from './permissions'

export interface AuthUser {
  id_usuario: number
  id_empleado: number
  nombre_usuario: string
  nombre_completo: string
  cargo: string
  id_sede: number
}

interface AuthContextValue {
  user: AuthUser | null
  token: string | null
  permissions: readonly string[]
  ready: boolean
  hasPermission: (permission: string) => boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

function readStoredUser(): AuthUser | null {
  try {
    const raw = sessionStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) as AuthUser : null
  } catch {
    sessionStorage.removeItem(USER_KEY)
    return null
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate()
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY))
  const [user, setUser] = useState<AuthUser | null>(readStoredUser)
  const [permissions, setPermissions] = useState<string[]>(() => permissionsFromToken(token))
  const [ready, setReady] = useState(false)
  const navigateRef = useRef(navigate)
  const initialTokenRef = useRef(token)
  const initialVerificationRef = useRef<Promise<
    AuthUser & { correo: string | null; roles?: string[]; permissions?: string[] }
  > | null>(null)
  const sessionClearedRef = useRef(false)

  const clearSession = useCallback((expired: boolean) => {
    if (sessionClearedRef.current) return
    sessionClearedRef.current = true
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(USER_KEY)
    setToken(null)
    setUser(null)
    setPermissions([])
    setReady(true)
    navigateRef.current('/login', {
      replace: true,
      ...(expired ? { state: { expired: true } } : {}),
    })
  }, [])

  const logout = useCallback(() => {
    clearSession(false)
  }, [clearSession])

  useEffect(() => {
    navigateRef.current = navigate
  }, [navigate])

  useEffect(() => {
    const expire = () => clearSession(true)
    window.addEventListener('retail:session-expired', expire)
    return () => window.removeEventListener('retail:session-expired', expire)
  }, [clearSession])

  useEffect(() => {
    let active = true
    async function verifyInitialSession() {
      if (!initialTokenRef.current) {
        setUser(null)
        setReady(true)
        return
      }
      setReady(false)
      try {
        if (!initialVerificationRef.current) {
          initialVerificationRef.current = api.identidad
            .get<AuthUser & { correo: string | null; roles?: string[]; permissions?: string[] }>('/auth/me')
            .then(({ data }) => data)
        }
        const data = await initialVerificationRef.current
        if (active) {
          setUser({
            id_usuario: data.id_usuario,
            id_empleado: data.id_empleado,
            nombre_usuario: data.nombre_usuario,
            nombre_completo: data.nombre_completo,
            cargo: data.cargo,
            id_sede: data.id_sede,
          })
          setPermissions(
            Array.isArray(data.permissions)
              ? data.permissions
              : permissionsFromToken(initialTokenRef.current),
          )
          sessionStorage.setItem(USER_KEY, JSON.stringify(data))
        }
      } catch {
        if (active) clearSession(true)
      } finally {
        if (active) setReady(true)
      }
    }
    void verifyInitialSession()
    return () => { active = false }
  }, [clearSession])

  const login = useCallback(async (username: string, password: string) => {
    sessionClearedRef.current = false
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(USER_KEY)
    setToken(null)
    setUser(null)
    setPermissions([])
    setReady(false)
    try {
      const { data } = await api.identidad.post<{ access_token: string; user: AuthUser }>(
        '/auth/login',
        { nombre_usuario: username, password },
      )
      sessionStorage.setItem(TOKEN_KEY, data.access_token)
      sessionStorage.setItem(USER_KEY, JSON.stringify(data.user))
      setToken(data.access_token)
      setUser(data.user)
      setPermissions(permissionsFromToken(data.access_token))
      setReady(true)
    } catch (error) {
      sessionStorage.removeItem(TOKEN_KEY)
      sessionStorage.removeItem(USER_KEY)
      setToken(null)
      setUser(null)
      setPermissions([])
      setReady(true)
      throw new Error(errorMessage(error))
    }
  }, [])

  const hasPermission = useCallback(
    (permission: string) => ready && token !== null
      && (permissions.includes(permission) || permissions.includes('*')),
    [permissions, ready, token],
  )

  const value = useMemo(
    () => ({ user, token, permissions, ready, hasPermission, login, logout }),
    [user, token, permissions, ready, hasPermission, login, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth debe usarse dentro de AuthProvider')
  return value
}
