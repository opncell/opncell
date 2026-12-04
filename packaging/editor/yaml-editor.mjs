import {search, searchKeymap} from '@codemirror/search';
import {EditorView, lineNumbers, keymap} from '@codemirror/view';
import {syntaxHighlighting, defaultHighlightStyle, indentOnInput, indentUnit, foldGutter, foldKeymap, foldAll, unfoldAll} from '@codemirror/language';
import {yaml} from '@codemirror/lang-yaml';
import {autocompletion, startCompletion} from '@codemirror/autocomplete';
import {linter} from '@codemirror/lint';
import {indentWithTab, defaultKeymap, history, historyKeymap} from '@codemirror/commands';
import {optionsAt} from './yaml-completion.mjs';

window.OPNcellYamlEditor = function (textarea, schema, request, originalText = null) {
  const host = document.createElement('div');
  host.style.fontSize = window.getComputedStyle(textarea.closest('form') || textarea.parentElement).fontSize;
  textarea.after(host);
  const toolbar = document.createElement('div');
  toolbar.style.marginBottom = '8px';
  const complete = document.createElement('button');
  complete.type = 'button'; complete.className = 'btn btn-primary'; complete.style.fontWeight = '700';
  complete.textContent = 'Suggest fields';
  const hint = document.createElement('span');
  const mac = /Mac|iPhone|iPad/.test(navigator.platform);
  hint.textContent = ` ${mac ? '⌘⇧Space' : 'Ctrl-Space'}: suggestions · ${mac ? '⌘F' : 'Ctrl-F'}: search · gutter arrows: fold sections`;

  toolbar.style.display = 'flex'; toolbar.style.gap = '8px'; toolbar.style.flexWrap = 'wrap'; toolbar.style.alignItems = 'center';
  function button(label, action) {
    const button = document.createElement('button'); button.type = 'button';
    button.className = 'btn btn-primary'; button.style.fontWeight = '700'; button.textContent = label;
    button.addEventListener('click', action); toolbar.append(button);
  }
  toolbar.append(complete);
  button('Collapse sections', () => foldAll(view));
  button('Expand sections', () => unfoldAll(view));
  button('Reset edits', () => view.dispatch({changes:{from:0,to:view.state.doc.length,insert:initialText}}));
  toolbar.append(hint); host.append(toolbar);
  const status = document.createElement('div');
  status.setAttribute('role', 'status'); status.style.marginTop = '8px';
  const issues = document.createElement('ul');
  issues.style.marginTop = '8px'; issues.setAttribute('aria-label', 'YAML validation details');
  let validationFailed = false;
  async function lint(view) {
    const text = view.state.doc.toString();
    try {
      const result = await request(text);
      if (view.state.doc.toString() !== text) return [];
      if (result.result !== 'ok') throw new Error(result.message || 'Validation unavailable');
      const diagnostics = result.diagnostics || [];
      issues.replaceChildren();
      for (const diagnostic of diagnostics) {
        const item = document.createElement('li');
        const jump = document.createElement('button');
        jump.type = 'button'; jump.className = 'btn btn-link';
        jump.style.whiteSpace = 'normal'; jump.style.textAlign = 'left'; jump.style.padding = '2px 0';
        jump.style.color = diagnostic.severity === 'error' ? '#a94442' : '#8a6d3b';
        jump.textContent = `${diagnostic.severity === 'error' ? 'Error' : 'Warning'} · line ${(diagnostic.line || 0) + 1} · ${(diagnostic.path || []).join('.')}: ${diagnostic.message}`;
        jump.addEventListener('click', () => {
          const line = view.state.doc.line(Math.min(view.state.doc.lines, Math.max(1, (diagnostic.line || 0) + 1)));
          unfoldAll(view);
          view.dispatch({selection:{anchor:line.from},scrollIntoView:true});
          view.focus();
        });
        item.append(jump); issues.append(item);
      }
      const errors = diagnostics.filter(d => d.severity === 'error').length;
      const warnings = diagnostics.filter(d => d.severity === 'warning').length;
      status.textContent = errors ? `${errors} error(s), ${warnings} warning(s)` :
        warnings ? `${warnings} warning(s); unknown fields are retained` : 'YAML and known-field checks passed';
      status.style.color = errors ? '#a94442' : warnings ? '#8a6d3b' : '#3c763d';
      validationFailed = false;
      return diagnostics.map(d => {
        const line = view.state.doc.line(Math.min(view.state.doc.lines, Math.max(1, (d.line || 0) + 1)));
        const from = Math.min(line.to, line.from + (d.column || 0));
        return {from, to: Math.min(line.to, from + 1), severity:d.severity,
          message: (d.path?.length ? d.path.join('.') + ': ' : '') + d.message};
      });
    } catch (error) {
      issues.replaceChildren();
      validationFailed = true;
      status.textContent = 'Validation unavailable. Apply will still require backend validation.';
      status.style.color = '#a94442';
      return [];
    }
  }
  const initialText = originalText === null ? textarea.value : originalText;
  const view = new EditorView({
    doc: textarea.value,
    extensions:[lineNumbers(), foldGutter(), search(), history(), syntaxHighlighting(defaultHighlightStyle), indentOnInput(), indentUnit.of('  '),
      yaml(), keymap.of([{key:'Mod-Shift-Space', run:startCompletion, preventDefault:true}, indentWithTab, ...defaultKeymap, ...historyKeymap, ...foldKeymap, ...searchKeymap]), EditorView.lineWrapping,
      EditorView.theme({'&': {border:'1px solid #ccc',fontSize:'13px'}, '.cm-scroller':{overflow:'auto',height:'60vh',minHeight:'440px',fontSize:'inherit',lineHeight:'1.45'},
        '.cm-gutters':{fontSize:'inherit'}, '.cm-tooltip':{fontSize:'inherit'},
        '.cm-content':{minHeight:'440px',fontFamily:'monospace'}}),
      autocompletion({override:[context => {
        const word = context.matchBefore(/[A-Za-z0-9_-]*/);
        if (!context.explicit && word.from === word.to) return null;
        return {from:word.from, options:optionsAt(schema, context.state.doc.toString(), context.pos).map(option => {
          if (option.type !== 'property') return option;
          return {...option, apply:(view, completion, from, to) => {
            const tail = view.state.sliceDoc(to, view.state.doc.lineAt(to).to);
            const insert = /^\s*:/.test(tail) ? option.label : option.apply;
            view.dispatch({changes:{from,to,insert},selection:{anchor:from+insert.length}});
          }};
        })};
      }]}), linter(lint, {delay:500}),
      EditorView.updateListener.of(update => {
        if (update.docChanged) {
          textarea.value = update.state.doc.toString();
          window.jQuery(textarea).trigger('input').trigger('change');
        }
      })], parent:host
  });
  host.append(status, issues); textarea.style.display = 'none';
  complete.addEventListener('click', () => {view.focus();startCompletion(view);});
  // Form reloads and successful applies can update the underlying textarea.
  window.jQuery(textarea).on('change.opncell-editor', () => {
    if (textarea.value !== view.state.doc.toString()) view.dispatch({changes:{from:0,to:view.state.doc.length,insert:textarea.value}});
  });
  return {view, validationUnavailable:() => validationFailed, destroy:() => {view.destroy();host.remove();window.jQuery(textarea).off('change.opncell-editor');textarea.style.display='';}};
};
