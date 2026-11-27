import { useCallback, useEffect, useState } from 'react'

export const ROUTE_TO_VIEW = {
  '/ask': 'ask',
  '/documents': 'docs',
  '/upload': 'upload',
  '/ops': 'ops',
}

export const VIEW_TO_ROUTE = {
  ask: '/ask',
  docs: '/documents',
  upload: '/upload',
  ops: '/ops',
}

function getPathFromWindow() {
  const path = window.location.pathname.toLowerCase()
  return ROUTE_TO_VIEW[path] ? path : '/ask'
}

export function useSpaRouter(signedIn) {
  const [pathname, setPathname] = useState(() =>
    signedIn ? getPathFromWindow() : '/login',
  )

  useEffect(() => {
    const target = signedIn ? getPathFromWindow() : '/login'
    if (window.location.pathname !== target) {
      window.history.replaceState(null, '', target)
    }
  }, [signedIn])

  useEffect(() => {
    function handlePopState() {
      if (!signedIn) {
        window.history.replaceState(null, '', '/login')
        setPathname('/login')
        return
      }
      setPathname(getPathFromWindow())
    }

    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [signedIn])

  const navigateToView = useCallback((viewId, { replace = false } = {}) => {
    const nextPath = VIEW_TO_ROUTE[viewId] || '/ask'
    if (window.location.pathname !== nextPath) {
      if (replace) {
        window.history.replaceState(null, '', nextPath)
      } else {
        window.history.pushState(null, '', nextPath)
      }
    }
    setPathname(nextPath)
  }, [])

  const navigateToLogin = useCallback(() => {
    if (window.location.pathname !== '/login') {
      window.history.pushState(null, '', '/login')
    }
    setPathname('/login')
  }, [])

  const activeView = signedIn ? ROUTE_TO_VIEW[pathname] || 'ask' : 'login'

  return {
    pathname,
    activeView,
    navigateToView,
    navigateToLogin,
  }
}
