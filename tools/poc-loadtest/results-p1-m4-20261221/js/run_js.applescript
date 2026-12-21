on run argv
  set jsPath to item 1 of argv
  set urlMatch to item 2 of argv
  set jsCode to read POSIX file jsPath as «class utf8»
  tell application "Safari"
    repeat with w in windows
      repeat with d in documents of w
        try
          if URL of d contains urlMatch then
            return do JavaScript jsCode in d
          end if
        end try
      end repeat
    end repeat
  end tell
  return "ERR:DOC-NOT-FOUND"
end run
