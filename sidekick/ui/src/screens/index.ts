// Page registry: maps a registered page id to its screen component. Add a page = one file + one line here.
import type { Component } from 'svelte';
import Intro from './intro/Intro.svelte';
import Auth from './auth/Auth.svelte';
import Setup from './setup/Setup.svelte';
import Home from './home/Home.svelte';
import Games from './games/Games.svelte';
import Game from './game/Game.svelte';
import Friends from './friends/Friends.svelte';
import Library from './library/Library.svelte';

export const screens: Record<string, Component<any>> = {
  intro: Intro, auth: Auth, setup: Setup, home: Home, games: Games, game: Game, friends: Friends, library: Library,
};
