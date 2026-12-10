import { page } from '../pages';

// Sidebar: four places, never more (docs/gui.md §3).
page({ id: 'home', title: 'Home', icon: 'home', nav: 1, tabs: ['Featured', 'New co-op', 'Coming soon'] });
page({ id: 'games', title: 'My Games', icon: 'grid', nav: 2 });
page({ id: 'friends', title: 'Friends', icon: 'users', nav: 3, tabs: ['Friends', 'Requests', 'Transfers'] });
page({ id: 'library', title: 'Library', icon: 'save', nav: 4, tabs: ['Saves', 'Files'] });

// Not in the sidebar: reached from the flow.
page({ id: 'intro', title: 'SplitSync', icon: 'mark' });
page({ id: 'auth', title: 'Sign in', icon: 'mark' });
page({ id: 'setup', title: 'Set up your profile', icon: 'mark', status: 'planned', needs: 'profile' });
page({ id: 'game', title: 'Game', icon: 'grid' });
