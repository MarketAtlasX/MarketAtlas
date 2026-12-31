import NavigationRail from '../features/world-command/NavigationRail'
import AtlasConsole from '../features/world-command/tabs/AtlasConsole'
import { AtlasCommandGuide } from './ui/AtlasCommandGuide'

export default function AtlasPage() {
  return (
    <main className="flex h-full">
      <NavigationRail />
      <div className="mx-auto flex min-w-0 max-w-6xl flex-1 gap-8 p-3 md:p-8">
        <div className="min-w-0 flex-1"><AtlasConsole /></div>
        <aside className="hidden w-72 overflow-y-auto lg:block">
          <h2 className="mb-4 font-medium">Command reference</h2>
          <AtlasCommandGuide />
        </aside>
      </div>
    </main>
  )
}
