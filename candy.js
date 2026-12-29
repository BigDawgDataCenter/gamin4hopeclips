// December 1 to January 5, by the visitor's own calendar, every year: the headline plate gets a candy cane edge (site.css)
(d => { if (d.getMonth() === 11 || (d.getMonth() === 0 && d.getDate() <= 5)) document.documentElement.classList.add('candy'); })(new Date());
