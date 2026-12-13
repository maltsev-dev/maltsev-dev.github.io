/**
 * The channels a visitor can reach the author on, in one place.
 *
 * The four channels sat in two files: the header drew them as icons and the
 * letter modal drew them as a list. The mail address was written by hand in
 * three places — the header, the modal and the schema of a page — so a
 * visitor could be shown one address in the header and another in the modal,
 * while the structured data of a page named a third.
 *
 * The values live here once. The header renders the file, the contact block of
 * the profile renders the same file, and the schema of a page reads the mail
 * from it. The project keeps one source per value, the way `skills.ts` keeps
 * the toolkit.
 */

/** A way to reach the author. */
export interface Channel {
  /** The name of the channel, as the label of the link. */
  name: string;
  /** The value of the channel, as the text of the link. */
  value: string;
  /** Where the channel leads. */
  href: string;
}

/**
 * The resume, which is a link with a download on it.
 *
 * `download` is same-origin, so the browser saves the file instead of
 * navigating to it. The PDF lives in `static/resume.pdf`.
 */
export interface Resume extends Channel {
  /** The name the browser saves the file under. */
  download: string;
}

/**
 * The one address the site writes to.
 *
 * It is written here rather than in the channels so that the mail channel
 * below is built from it and cannot name a different one.
 */
export const CONTACT_EMAIL = 'mr.a.maltsev@gmail.com';

/**
 * The four channels, in the order the header shows them.
 *
 * The order is the order of the header today, so the bar keeps the sequence a
 * visitor already knows.
 */
export const CHANNELS: Channel[] = [
  {
    name: 'GitHub',
    value: 'github.com/maltsev-dev',
    href: 'https://github.com/maltsev-dev',
  },
  {
    name: 'LinkedIn',
    value: 'linkedin.com/in/a-maltsev',
    href: 'https://www.linkedin.com/in/a-maltsev',
  },
  {
    name: 'Telegram',
    value: '@a_maltsev_dev',
    href: 'https://t.me/a_maltsev_dev',
  },
  {
    name: 'Email',
    value: CONTACT_EMAIL,
    href: `mailto:${CONTACT_EMAIL}`,
  },
];

/**
 * The resume.
 *
 * The saved name is spelled one way and one way only: the name of the author,
 * hyphenated, with the document named after it. The repo used to carry three
 * spellings of the same file — `Anatolii-Maltsev-resume.pdf` at the root,
 * `Anatolii_Maltsev_Resume.pdf` beside it, and `resume.pdf` in `static/` —
 * and the one the browser used did not match any of the other two.
 */
export const RESUME: Resume = {
  name: 'Resume',
  value: 'Anatolii-Maltsev-Resume.pdf',
  href: '/resume.pdf',
  download: 'Anatolii-Maltsev-Resume.pdf',
};

/**
 * Whether a link leaves the site.
 *
 * A link that leaves opens in a new tab and carries `rel="noopener"`. The
 * rule lives here because two places render the channels — the header and
 * the contact block of the profile — and the two must not disagree about
 * which links are outside.
 */
export const isOutside = (href: string): boolean => href.startsWith('http');
