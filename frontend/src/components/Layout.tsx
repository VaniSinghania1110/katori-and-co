import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  BookOpen,
  ChefHat,
  Flame,
  Home,
  LogIn,
  LogOut,
  Menu,
  Upload,
  User,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const navItems = [
  { to: '/', label: 'Masala Dabba', icon: Home, end: true },
  { to: '/cook', label: 'Mummy Mode', icon: Flame },
  { to: '/analyze', label: 'Nuskha Lab', icon: Upload },
  { to: '/cookbook', label: 'Recipe Kitaab', icon: BookOpen },
];

export function Layout() {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const isMummyMode = pathname.startsWith('/cook');
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="kitchen-bg min-h-screen overflow-x-clip text-[#2B2118]">
      {/* Sticky Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-[#E5DAC8] bg-[#FBF6EC]/92 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 md:px-6">
          <Link to="/" className="flex items-center gap-2.5 group">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#C24D2C] text-[#FFF9EF] shadow-sm transition group-hover:scale-105">
              <ChefHat className="h-5 w-5" />
            </span>
            <div>
              <div className="font-display text-xl font-extrabold leading-none text-[#2B2118]">
                Katori &amp; Co.
              </div>

            </div>
          </Link>

          {/* Desktop Navigation */}
          <nav className="hidden items-center gap-1 lg:flex">
            {navItems.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `flex min-h-[40px] items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition ${isActive
                    ? 'bg-[#2B2118] text-[#FFF8EC] shadow-sm'
                    : 'text-[#5C4A3A] hover:bg-[#EFE4D0] hover:text-[#2B2118]'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>

          {/* Auth Controls + Mobile Trigger */}
          <div className="flex items-center gap-2">
            {user ? (
              <div className="hidden items-center gap-1.5 sm:flex">
                <Link
                  to="/cookbook"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#DECDB3] bg-white px-3 py-1.5 text-xs font-semibold text-[#2B2118]"
                >
                  <User className="h-3.5 w-3.5 text-[#C24D2C]" />
                  <span>{user.name}</span>
                </Link>
                <button
                  type="button"
                  onClick={logout}
                  aria-label="Logout"
                  className="inline-flex items-center gap-1 rounded-full border border-[#DECDB3] bg-white px-3 py-1.5 text-xs font-semibold text-[#6B5B4B] transition hover:border-[#9E2A2B] hover:text-[#9E2A2B]"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Logout</span>
                </button>
              </div>
            ) : (
              <div className="hidden items-center gap-1.5 sm:flex">
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#DECDB3] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#2B2118] transition hover:border-[#C24D2C]"
                >
                  <LogIn className="h-3.5 w-3.5 text-[#C24D2C]" />
                  Login
                </Link>
                <Link
                  to="/signup"
                  className="inline-flex items-center rounded-full bg-[#C24D2C] px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-[#9C381C]"
                >
                  Sign up
                </Link>
              </div>
            )}

            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              className="rounded-lg border border-[#DECDB3] bg-white p-2 text-[#2B2118] lg:hidden"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="border-t border-[#E5DAC8] bg-[#F4EDE0] px-4 py-3 lg:hidden">
            <div className="flex flex-col gap-1">
              {navItems.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ${isActive ? 'bg-[#2B2118] text-[#FFF8EC]' : 'text-[#5C4A3A]'
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </NavLink>
              ))}
              <div className="mt-2 flex gap-2 border-t border-[#DFD3BF] pt-2">
                {user ? (
                  <button
                    type="button"
                    onClick={() => {
                      logout();
                      setMobileOpen(false);
                    }}
                    className="flex-1 rounded-lg bg-white px-3 py-2 text-xs font-semibold text-[#9E2A2B]"
                  >
                    Logout ({user.name})
                  </button>
                ) : (
                  <>
                    <Link
                      to="/login"
                      onClick={() => setMobileOpen(false)}
                      className="flex-1 rounded-lg bg-white px-3 py-2 text-center text-xs font-semibold text-[#2B2118]"
                    >
                      Login
                    </Link>
                    <Link
                      to="/signup"
                      onClick={() => setMobileOpen(false)}
                      className="flex-1 rounded-lg bg-[#C24D2C] px-3 py-2 text-center text-xs font-semibold text-white"
                    >
                      Sign up
                    </Link>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </header>

      {/* Main Content */}
      <main
        className={
          isMummyMode
            ? 'mx-auto max-w-7xl px-4 py-3 md:px-6'
            : 'mx-auto max-w-7xl px-4 py-6 md:px-6 md:py-8'
        }
      >
        <Outlet />
      </main>

      {/* Footer (hidden on Mummy Mode so the entire screen fits with zero scroll) */}
      {!isMummyMode && (
        <footer className="mt-12 border-t border-[#E5DAC8] bg-[#F4EDE0]/60 py-6 text-center text-xs text-[#7A6652]">
          <div className="mx-auto max-w-7xl px-4">
            <strong className="font-serif text-[#2B2118]">Katori &amp; Co.</strong> · Naap nahi,
            andaaza chalta hai
          </div>
        </footer>
      )}
    </div>
  );
}
