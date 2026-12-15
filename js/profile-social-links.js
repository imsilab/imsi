(function () {
  'use strict';

  // Public links only (GitHub, homepage, LinkedIn, blog), from the HotBoard snapshot.
  const snapshotUrl = '/imsi/data/hotboard/people-links.json';

  const validUrl = value => {
    const url = String(value || '').trim();
    return /^https?:\/\//i.test(url) ? url : '';
  };

  function socialItem(url, label, iconClass) {
    const item = document.createElement('li');
    const anchor = document.createElement('a');
    const icon = document.createElement('i');
    anchor.href = url;
    anchor.target = '_blank';
    anchor.rel = 'noopener';
    anchor.setAttribute('aria-label', label);
    icon.className = `${iconClass} big-icon`;
    anchor.appendChild(icon);
    item.appendChild(anchor);
    return item;
  }

  function updateSocialLinks(person) {
    const profile = document.getElementById('profile');
    if (!profile) return;

    let list = profile.querySelector('.network-icon');
    if (!list) {
      list = document.createElement('ul');
      list.className = 'network-icon';
      list.setAttribute('aria-hidden', 'false');
      profile.appendChild(list);
    }

    list.querySelectorAll('li').forEach(item => {
      if (item.querySelector('.fa-github, .fa-globe')) item.remove();
    });

    const github = validUrl(person && person.Github);
    const homepage = validUrl(person && person.Homepage);
    if (github) {
      list.appendChild(socialItem(github, 'GitHub', 'fab fa-github'));
    }
    if (homepage) {
      list.appendChild(socialItem(homepage, 'Personal homepage', 'fas fa-globe'));
    }
    if (!list.children.length) list.remove();
  }

  async function initialize() {
    const name = document.querySelector('#profile .portrait-title h2');
    if (!name) return;
    try {
      const response = await fetch(snapshotUrl);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const rows = await response.json();
      const profileName = name.textContent.trim().toLowerCase();
      const person = rows.find(row =>
        String(row.Name_EN_FULL || '').trim().toLowerCase() === profileName
      );
      updateSocialLinks(person || null);
    } catch (error) {
      console.error('Profile social links could not be refreshed:', error);
    }
  }

  initialize();
})();
