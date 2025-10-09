# Troubleshooting Guide

## Common Issues and Solutions

### 1. Timepicker Issues

**Problem**: End time gets overridden to match start time
**Solution**: The tool includes multiple fallback methods. Check debug output for details.

**Problem**: Time format not accepted
**Solution**: Try different formats:
- `9:00 AM` → `09:00 AM`
- `9:00 AM` → `9:00 am`
- `9:00 AM` → `09:00`

### 2. Select2 Dropdown Issues

**Problem**: Project/Task dropdown not loading
**Solution**:
- Check network connectivity
- Verify project code exists
- Wait for AJAX requests to complete

**Problem**: Option not found
**Solution**:
- Verify project code is correct
- Check if project is active
- Try partial matches

### 3. Login Issues

**Problem**: Login fails
**Solutions**:
- Verify username/password
- Check URL is correct
- Ensure no 2FA is required
- Clear browser cache

**Problem**: Page not loading
**Solutions**:
- Check internet connection
- Verify URL accessibility
- Try different browser

### 4. Save Issues

**Problem**: Save button not found
**Solutions**:
- Check if form is fully loaded
- Wait for overlays to disappear
- Try different selectors

**Problem**: Validation errors
**Solutions**:
- Check all required fields are filled
- Verify time ranges are valid
- Ensure project is selected

### 5. Alert Handling

**Problem**: Unexpected alerts
**Solution**: The tool automatically handles common alerts. For custom alerts, modify the alert handling code.

## Debug Information

### Enable Debug Logging

Add to the top of the script:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check Browser Console

The tool logs detailed information about:
- Element interactions
- Timepicker behavior
- Select2 operations
- Save process

### Common Debug Messages

- `[DEBUG] Time verification - Start: 'X', End: 'Y'`
- `[DEBUG] Trying variant: 'Z'`
- `[DEBUG] After variant 'Z': current value = 'W'`
- `[SUCCESS] Variant 'Z' produced different value from start time`

## Performance Issues

### Slow Execution

**Causes**:
- Network latency
- Complex timepicker interactions
- Large number of entries

**Solutions**:
- Reduce retry attempts
- Increase timeout values
- Process entries in smaller batches

### Memory Issues

**Causes**:
- Long-running sessions
- Large datasets
- Browser memory leaks

**Solutions**:
- Restart browser periodically
- Process data in chunks
- Clear browser cache

## Browser Issues

### Chrome Crashes

**Solutions**:
- Update Chrome to latest version
- Use headless mode
- Reduce memory usage
- Disable extensions

### Element Not Found

**Solutions**:
- Increase wait times
- Check element selectors
- Verify page structure
- Use different locators

## Network Issues

### Timeout Errors

**Solutions**:
- Increase timeout values
- Check network stability
- Use VPN if needed
- Retry failed operations

### Connection Refused

**Solutions**:
- Check firewall settings
- Verify proxy configuration
- Test URL accessibility
- Contact network administrator

## Data Issues

### CSV Parsing Errors

**Solutions**:
- Check CSV format
- Verify encoding (UTF-8)
- Remove special characters
- Validate date/time formats

### Excel Reading Issues

**Solutions**:
- Install openpyxl
- Check file format
- Verify sheet names
- Test with sample data

## Getting Help

### Before Reporting Issues

1. Check this troubleshooting guide
2. Enable debug logging
3. Test with minimal data
4. Verify all dependencies

### Information to Include

- Python version
- Operating system
- Browser version
- Error messages
- Debug output
- Sample data

### Contact Information

- Create an issue in the repository
- Include detailed error information
- Provide sample data (anonymized)
- Describe expected vs actual behavior
