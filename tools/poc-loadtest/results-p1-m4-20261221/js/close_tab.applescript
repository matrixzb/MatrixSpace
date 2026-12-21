on run argv
  set urlMatch to item 1 of argv
  tell application "Safari"
    repeat with w in windows
      set docList to documents of w
      repeat with d in docList
        try
          if URL of d contains urlMatch then
            close d
            return "CLOSED"
          end if
        end try
      end repeat
    end repeat
  end tell
  return "NO-TAB"
end run
