interface SidebarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

export const Sidebar = ({ activeTab, setActiveTab }: SidebarProps) => {
  const navItems = [
    { id: 'overview', label: 'Overview' },
    { id: 'discover', label: 'Discover Businesses' },
    { id: 'saved', label: 'Saved Leads' },
    { id: 'settings', label: 'Settings' },
  ];

  return (
    <aside className="w-64 border-r border-zinc-800 bg-zinc-950 flex flex-col hidden md:flex">
      <div className="p-6 border-b border-zinc-800">
        <h1 className="text-lg font-bold tracking-tight text-zinc-100">ProspectLens</h1>
        <p className="text-xs text-zinc-500 mt-0.5">Lead Intelligence Platform</p>
      </div>
      <nav className="flex-1 p-4 space-y-1">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => setActiveTab(item.id)}
            className={`w-full text-left px-3 py-2 rounded text-sm transition-colors ${
              activeTab === item.id
                ? 'bg-zinc-800 text-zinc-100 font-medium'
                : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900'
            }`}
          >
            {item.label}
          </button>
        ))}
      </nav>
      <div className="p-4 border-t border-zinc-800 text-xs text-zinc-600">
        Powered by OpenStreetMap
      </div>
    </aside>
  );
};
